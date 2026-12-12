# Generated cards don't remember their routine

Cards generated from a routine are ordinary cards with no link back to the routine that made them. Generating is a one-off copy: the routine supplies a title, description, labels and assignees, and from then on the card lives like any other (moved, edited, archived, completed). We chose this to keep routines simple and cards free of special cases: search, the done list, permissions and agents never need to know where a card came from, and editing or deleting a routine can't affect cards already on the board.

## Consequences

- Generating never looks at earlier cards: unfinished ones are left alone, and generating twice makes duplicates (the dialog's preview and "last generated" note are the only guard).
- Features that need the link, such as "archive last run's leftovers" or "skip routines that still have open cards", would need a reference added to cards. Cards generated before that change could never be traced back to their routine.
