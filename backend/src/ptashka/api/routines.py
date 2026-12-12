"""Routine endpoints addressed by routine id (listing, creating and generating live under
/api/boards/{id}/routines)."""

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ptashka.auth.board_access import RoutineAccess, routine_access
from ptashka.db.database import DbSession
from ptashka.models.db import BoardRole
from ptashka.models.schemas import MoveRequest, RoutineSchema, RoutineUpdateRequest
from ptashka.services import routine_service
from ptashka.services.board_service import InvalidMoveError

router = APIRouter(prefix="/api/routines", tags=["routines"])


@router.patch("/{routine_id}", response_model=RoutineSchema)
def update_routine(
    db: DbSession,
    request: RoutineUpdateRequest,
    access: RoutineAccess = Depends(routine_access(BoardRole.EDITOR)),
) -> RoutineSchema:
    """Change fields; `label_ids` / `assignee_ids`, when sent, replace the whole set."""
    try:
        routine = routine_service.update_routine(db, access.routine, request.model_dump(exclude_unset=True))
    except routine_service.NotOnBoardError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    return RoutineSchema.model_validate(routine)


@router.post("/{routine_id}/move", response_model=RoutineSchema)
def move_routine(
    db: DbSession,
    request: MoveRequest,
    access: RoutineAccess = Depends(routine_access(BoardRole.EDITOR)),
) -> RoutineSchema:
    try:
        routine = routine_service.move_routine(db, access.routine, request.after_id)
    except InvalidMoveError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    return RoutineSchema.model_validate(routine)


@router.delete("/{routine_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_routine(
    db: DbSession,
    access: RoutineAccess = Depends(routine_access(BoardRole.EDITOR)),
) -> Response:
    """Delete for good. Cards generated from it stay: they're ordinary cards."""
    routine_service.delete_routine(db, access.routine)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
