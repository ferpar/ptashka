"""Pure rules for generating cards from routines: plain values in, plain values out.

No session and no clock, like card_rules.py: routine_service loads the board, asks these functions
what to do, and saves the result. The specification is tests/test_routine_rules.py.

Generated cards are ordinary cards with no link back to their routine
(docs/adr/0001-generated-cards-are-plain-cards.md), so nothing here looks at earlier cards.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

MAX_COUNT = 20
# A card title allows 200 characters; " (20/20)" takes 8 of them.
MAX_TITLE = 190


@dataclass(frozen=True)
class ListSlot:
    """What the rules need to know about a list."""

    id: int
    name: str
    position: float
    is_done: bool
    archived: bool


@dataclass(frozen=True)
class RoutineSpec:
    title: str
    description: str | None
    count: int
    label_ids: frozenset[int]
    assignee_ids: frozenset[int]


@dataclass(frozen=True)
class PlannedCard:
    title: str
    description: str | None
    label_ids: tuple[int, ...]  # Sorted, so plans compare equal regardless of set order.
    assignee_ids: tuple[int, ...]


def card_titles(title: str, count: int) -> list[str]:
    """One title per card: "Gym (1/3)", "Gym (2/3)"...; a single card keeps the plain title."""
    if count == 1:
        return [title]
    return [f"{title} ({i}/{count})" for i in range(1, count + 1)]


def target_problem(target: ListSlot) -> str | None:
    """Why cards can't be generated into `target`, or None if they can."""
    if target.archived:
        return f"{target.name} is archived: pick another list"
    if target.is_done:
        return f"Can't generate into the done list ({target.name}): the cards would start completed"
    return None


def default_target(lists: Sequence[ListSlot]) -> ListSlot | None:
    """The leftmost list cards can be generated into (None: there isn't one)."""
    eligible = [slot for slot in lists if target_problem(slot) is None]
    return min(eligible, key=lambda slot: (slot.position, slot.id), default=None)


def plan(routines: Sequence[RoutineSpec], batch_label_ids: Iterable[int]) -> list[PlannedCard]:
    """The cards to create, in routine order. Each gets its routine's labels plus the batch's."""
    batch = frozenset(batch_label_ids)
    return [
        PlannedCard(
            title=title,
            description=routine.description,
            label_ids=tuple(sorted(routine.label_ids | batch)),
            assignee_ids=tuple(sorted(routine.assignee_ids)),
        )
        for routine in routines
        for title in card_titles(routine.title, routine.count)
    ]
