# Ptashka

A shared task manager where people and AI agents organise work as cards on boards.

## Language

### Boards

**Board**:
A shared space of work, owned and used by its members.
_Avoid_: Project, workspace

**List**:
A column of a board holding cards in order.
_Avoid_: Column, lane, stage

**Done list**:
The one list of a board where cards count as completed.
_Avoid_: Completed column

**Card**:
One piece of work on a board, living in exactly one list.
_Avoid_: Task, item, ticket

**Label**:
A named, coloured tag that belongs to one board and can be put on its cards.
_Avoid_: Tag, category

**Activity**:
An entry in a board's history recording who changed what.
_Avoid_: Event, log entry; never use it for work to be done

### Routines

**Routine**:
A piece of regular work kept on a board so its cards can be generated again and again, along with how many cards it makes each time.
_Avoid_: Recurring activity, recurring task, template

**Generate**:
Turn a board's routines into new cards in a chosen list, in one go.
_Avoid_: Spawn, instantiate, repeat
