"""Routines: regular work kept on a board, and generating cards from them.

The decisions (titles, which list, which labels) are pure functions in routine_rules.py; this
module loads what they need and saves what they decide.
"""

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ptashka.models.db import (
    ActivityKind,
    Board,
    BoardList,
    BoardMember,
    Card,
    CardAssignee,
    CardLabel,
    Label,
    Routine,
    RoutineAssignee,
    RoutineLabel,
    User,
)
from ptashka.services import activity_service, locks, ordering, routine_rules
from ptashka.services.board_service import InvalidMoveError
from ptashka.services.routine_rules import ListSlot


class NotOnBoardError(Exception):
    """An id in the request (label, assignee, routine, list) isn't on this board. → 422"""


class BoardArchivedError(Exception):
    """Archived boards don't generate cards. → 409"""


# ── Reading ──


def _ordered(db: Session, board_id: int, exclude_id: int | None = None) -> list[Routine]:
    stmt = (
        select(Routine)
        .where(Routine.board_id == board_id)
        .order_by(Routine.position, Routine.id)
        .options(selectinload(Routine.label_links), selectinload(Routine.assignee_links))
    )
    if exclude_id is not None:
        stmt = stmt.where(Routine.id != exclude_id)
    return list(db.scalars(stmt))


def routines_for_board(db: Session, board_id: int) -> list[Routine]:
    """In order, with their links loaded (three queries, however many routines)."""
    return _ordered(db, board_id)


def _slots(db: Session, board_id: int) -> list[ListSlot]:
    lists = db.scalars(select(BoardList).where(BoardList.board_id == board_id))
    return [_slot(lst) for lst in lists]


def _slot(board_list: BoardList) -> ListSlot:
    return ListSlot(
        id=board_list.id,
        name=board_list.name,
        position=board_list.position,
        is_done=board_list.is_done,
        archived=board_list.archived_at is not None,
    )


def default_list_id(db: Session, board_id: int) -> int | None:
    target = routine_rules.default_target(_slots(db, board_id))
    return target.id if target else None


# ── Managing routines ──


def create_routine(db: Session, board: Board, fields: dict[str, Any]) -> Routine:
    """New routines go at the end."""
    locks.lock(db, Board, board.id)  # Routines are ordered among their board's: same lock as lists.
    label_ids = _board_labels(db, board.id, fields.get("label_ids", []))
    assignee_ids = _board_members(db, board.id, fields.get("assignee_ids", []))
    siblings = _ordered(db, board.id)
    routine = Routine(
        board_id=board.id,
        title=fields["title"].strip(),
        description=fields.get("description"),
        count=fields.get("count", 1),
        position=ordering.place(siblings, len(siblings)),
    )
    _set_links(routine, label_ids, assignee_ids)
    db.add(routine)
    db.flush()
    db.refresh(routine)
    return routine


def update_routine(db: Session, routine: Routine, changes: dict[str, Any]) -> Routine:
    """Apply a PATCH (fields the client sent). Sent label/assignee lists replace the old ones."""
    if changes.get("title") is not None:
        routine.title = changes["title"].strip()
    if "description" in changes:
        routine.description = changes["description"]
    if changes.get("count") is not None:
        routine.count = changes["count"]
    if changes.get("label_ids") is not None:
        routine.label_links = [
            RoutineLabel(label_id=i, board_id=routine.board_id) for i in _board_labels(db, routine.board_id, changes["label_ids"])
        ]
    if changes.get("assignee_ids") is not None:
        routine.assignee_links = [
            RoutineAssignee(user_id=i, board_id=routine.board_id)
            for i in _board_members(db, routine.board_id, changes["assignee_ids"])
        ]
    db.flush()
    db.refresh(routine)
    return routine


def move_routine(db: Session, routine: Routine, after_id: int | None) -> Routine:
    """Put `routine` right after routine `after_id` (None = first)."""
    if after_id == routine.id:
        raise InvalidMoveError("A routine can't be placed after itself")
    locks.lock(db, Board, routine.board_id)
    siblings = _ordered(db, routine.board_id, exclude_id=routine.id)
    try:
        index = ordering.index_after([s.id for s in siblings], after_id)
    except ValueError:
        raise InvalidMoveError("after_id is not a routine on this board")
    routine.position = ordering.place(siblings, index)
    db.flush()
    db.refresh(routine)
    return routine


def delete_routine(db: Session, routine: Routine) -> None:
    """Gone for good: no card depends on a routine (they're plain copies)."""
    db.delete(routine)
    db.flush()


def _set_links(routine: Routine, label_ids: list[int], assignee_ids: list[int]) -> None:
    routine.label_links = [RoutineLabel(label_id=i, board_id=routine.board_id) for i in label_ids]
    routine.assignee_links = [RoutineAssignee(user_id=i, board_id=routine.board_id) for i in assignee_ids]


def _board_labels(db: Session, board_id: int, ids: Iterable[int]) -> list[int]:
    """The ids, deduplicated, if all are labels of the board. The composite FKs would refuse
    others too, but this gives a clear 422 instead of an IntegrityError."""
    wanted = set(ids)
    found = set(db.scalars(select(Label.id).where(Label.board_id == board_id, Label.id.in_(wanted))))
    if missing := wanted - found:
        raise NotOnBoardError(f"Not labels of this board: {', '.join(map(str, sorted(missing)))}")
    return sorted(wanted)


def _board_members(db: Session, board_id: int, ids: Iterable[int]) -> list[int]:
    wanted = set(ids)
    found = set(
        db.scalars(select(BoardMember.user_id).where(BoardMember.board_id == board_id, BoardMember.user_id.in_(wanted)))
    )
    if missing := wanted - found:
        raise NotOnBoardError(f"Only members of the board can be assigned (not: {', '.join(map(str, sorted(missing)))})")
    return sorted(wanted)


# ── Generating ──


def generate(
    db: Session,
    actor: User,
    board: Board,
    routine_ids: list[int],
    list_id: int | None,
    label_ids: list[int],
) -> tuple[BoardList, list[Card]]:
    """Create the cards for `routine_ids` at the bottom of a list, all or nothing.

    Everything is checked before the first write; if anything is wrong an exception is raised and
    the request's unit of work rolls back, so a generation never half happens.
    """
    if board.archived_at is not None:
        raise BoardArchivedError("The board is archived: restore it to generate cards")

    if list_id is None:
        target = routine_rules.default_target(_slots(db, board.id))
        if target is None:
            raise InvalidMoveError("This board has no list to generate into: add one (other than the done list)")
        list_id = target.id
    board_list = db.get(BoardList, list_id)
    if board_list is None or board_list.board_id != board.id:
        raise NotOnBoardError("list_id is not a list on this board")
    # The one lock of this operation: cards are placed among the list's cards. Re-read after
    # locking, since the list may have been archived (or made the done list) meanwhile.
    board_list = locks.lock(db, BoardList, board_list.id)
    if problem := routine_rules.target_problem(_slot(board_list)):
        raise InvalidMoveError(problem)

    batch_labels = _board_labels(db, board.id, label_ids)
    wanted = set(routine_ids)
    routines = _ordered(db, board.id)
    if missing := wanted - {r.id for r in routines}:
        raise NotOnBoardError(f"Not routines of this board: {', '.join(map(str, sorted(missing)))}")
    chosen = [r for r in routines if r.id in wanted]  # Board order, not request order.

    planned = routine_rules.plan(
        [
            routine_rules.RoutineSpec(
                title=r.title,
                description=r.description,
                count=r.count,
                label_ids=frozenset(r.label_ids),
                assignee_ids=frozenset(r.assignee_ids),
            )
            for r in chosen
        ],
        batch_labels,
    )

    siblings: list[Card] = list(db.scalars(select(Card).where(Card.list_id == board_list.id).order_by(Card.position, Card.id)))
    cards: list[Card] = []
    for p in planned:
        card = Card(
            board_id=board.id,
            title=p.title,
            description=p.description,
            position=ordering.place(siblings, len(siblings)),  # The bottom always has room: no renumbering.
            created_by_id=actor.id,
            # Never completed: the done list can't be a target (routine_rules.target_problem).
        )
        card.board_list = board_list
        card.label_links = [CardLabel(label_id=i, board_id=board.id) for i in p.label_ids]
        card.assignee_links = [CardAssignee(user_id=i, board_id=board.id) for i in p.assignee_ids]
        siblings.append(card)
        cards.append(card)
    db.add_all(cards)
    db.flush()

    for card in cards:
        # An ordinary card.created, like any new card: agents polling the feed see each one.
        activity_service.record(
            db, actor, ActivityKind.CARD_CREATED, board.id, card, list_id=board_list.id, list_name=board_list.name
        )
    board.routines_generated_at = datetime.now(timezone.utc)
    board.routines_generated_by_id = actor.id
    db.flush()
    return board_list, cards
