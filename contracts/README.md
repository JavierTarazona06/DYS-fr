# Contract fixtures

Six canonical cases that Python and JavaScript both check (`tests/v2/contracts/`). The types are in `src/dysfr/contracts.py`, and `ui/contracts.js` mirrors them. The stand-ins (`src/dysfr/fakes.py` and `ui/bridge.fake.js`) must give the edits of the first two and of the last one.

- `name` and `about`: what the case is there for.
- `request`: what the window sends to `correct()`.
- `results`: the sequence of `Result`s in Python, with **codepoint** positions and the refused edits.
- `wire_events`: the events the window receives, with **UTF-16** positions. Refused edits are only a count. An engine that fails sends an `error` before its `result`.
- `rendered`: the text on screen after each result, with every `applied` edit active.

An `advanced` result drops the earlier edits inside its `replaced_span` and puts its own there.

A new field in `Edit` or `Result` is optional and has a default, so `results` stays valid as it is. If the field also goes to the window, add it to `wire_events`: the Python test compares them whole.
