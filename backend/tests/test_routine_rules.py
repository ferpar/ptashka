"""The rules for generating cards from routines, as explicit tables written by hand (not derived
from the code), so a wrong rule can't pass by agreeing with itself."""

import pytest

from ptashka.services.routine_rules import ListSlot, PlannedCard, RoutineSpec, card_titles, default_target, plan, target_problem


@pytest.mark.parametrize(
    ("title", "count", "expected"),
    [
        ("Laundry", 1, ["Laundry"]),  # One card: no numbering.
        ("Gym", 2, ["Gym (1/2)", "Gym (2/2)"]),
        ("Gym", 3, ["Gym (1/3)", "Gym (2/3)", "Gym (3/3)"]),
    ],
)
def test_card_titles(title: str, count: int, expected: list[str]) -> None:
    assert card_titles(title, count) == expected


def test_the_longest_title_still_fits_a_card() -> None:
    # Routines allow 190 characters and 20 cards; cards allow 200 characters.
    assert len(card_titles("x" * 190, 20)[-1]) <= 200


def slot(id: int, position: float, *, done: bool = False, archived: bool = False) -> ListSlot:
    return ListSlot(id=id, name=f"List {id}", position=position, is_done=done, archived=archived)


@pytest.mark.parametrize(
    ("lists", "expected_id"),
    [
        ([slot(1, 1024), slot(2, 2048), slot(3, 3072, done=True)], 1),  # The leftmost list.
        ([slot(2, 2048), slot(1, 1024)], 1),  # By position, not by the order given.
        ([slot(1, 1024, done=True), slot(2, 2048)], 2),  # Never the done list...
        ([slot(1, 1024, archived=True), slot(2, 2048)], 2),  # ...nor an archived one.
        ([slot(5, 1024), slot(4, 1024)], 4),  # Tied positions: the older list.
        ([slot(1, -512), slot(2, 1024)], 1),  # Positions can be negative (moved to the front).
        ([slot(1, 1024, done=True), slot(2, 2048, archived=True)], None),  # Nowhere to go.
        ([], None),
    ],
)
def test_default_target(lists: list[ListSlot], expected_id: int | None) -> None:
    target = default_target(lists)
    assert (target.id if target else None) == expected_id


@pytest.mark.parametrize(
    ("list_", "problem"),
    [
        (slot(1, 1024), None),
        (slot(1, 1024, archived=True), "List 1 is archived: pick another list"),
        (slot(1, 1024, done=True), "Can't generate into the done list (List 1): the cards would start completed"),
    ],
)
def test_target_problem(list_: ListSlot, problem: str | None) -> None:
    assert target_problem(list_) == problem


def test_plan_makes_cards_in_routine_order_with_combined_labels() -> None:
    gym = RoutineSpec(title="Gym", description="Leg day", count=2, label_ids=frozenset({7}), assignee_ids=frozenset({3}))
    laundry = RoutineSpec(title="Laundry", description=None, count=1, label_ids=frozenset(), assignee_ids=frozenset({3, 4}))

    assert plan([gym, laundry], batch_label_ids=[9, 7]) == [
        PlannedCard(title="Gym (1/2)", description="Leg day", label_ids=(7, 9), assignee_ids=(3,)),
        PlannedCard(title="Gym (2/2)", description="Leg day", label_ids=(7, 9), assignee_ids=(3,)),
        PlannedCard(title="Laundry", description=None, label_ids=(7, 9), assignee_ids=(3, 4)),
    ]


def test_plan_of_nothing_is_nothing() -> None:
    assert plan([], batch_label_ids=[1]) == []
