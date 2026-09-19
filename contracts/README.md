# Contract fixtures

Six canonical cases that Python and JavaScript both check (`tests/v2/contracts/`). Any track can replay them instead of a real engine.

- `request`: what the window sends to `correct()`.
- `results`: the sequence of `Result`s in Python, with **codepoint** positions and the refused edits.
- `wire_events`: the events the window receives, with **UTF-16** positions. Refused edits are only a count.
- `rendered`: the text on screen after each result, with every `applied` edit active.

An `advanced` result drops the earlier edits inside its `replaced_span` and puts its own there. New contract fields are optional and have a default, so these files stay valid as they are.
