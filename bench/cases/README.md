# Corpus of the bench

One case per line, in JSON. The files were written once and are edited by hand. Their names are in Spanish.

| File | Cases | What for |
|---|---:|---|
| `dev` | 30 | The QA corpus of 0.1, with the seed 20260908: 26 texts with injected mistakes and 4 correct ones. Rules may be adjusted by looking at its failures |
| `test` | 30 | New texts, also 26 with injected mistakes and 4 correct ones. **Nothing is adjusted with them**: look only at the totals |
| `realista24` | 24 | «Realistic»: short sentences with 103 wrong words in all. The goals set before writing version 2 count the wrong words left here ([audit](../../docs/audit-2.0.md)) |
| `realista` | 72 | Sentences with several mistakes each, 340 wrong words in all, and the kind of text in `tags`. They were written to compare AI models ([ADR-004](../../docs/adr/ADR-004-P4.md)) |
| `limpio` | 104 | «Clean»: correct texts. Any change is harm |
| `raros` | 30 | «Odd»: emojis, CRLF, links, blanks left on purpose, lists, an empty text |
| `largos` | 4 | «Long»: from 315 to 376 words, with three or four mistakes in each paragraph |
| `trampas` | 260 | «Traps»: harmful changes already known. The guard must not apply any |
| `arreglos` | 194 | «Fixes»: legitimate corrections already known, from the same batteries |
| `abierta/` | 514 | The open half of the exam of the guard, written by somebody who does not write the guard ([ADR-003](../../docs/adr/ADR-003-P3.md)) |
| `reservado/` | 516 | The sealed half. **Do not open it**: whoever has seen it can no longer be examined with it. `python bench/reserved_score.py sealed` only prints totals, and is for one run per finished version of the guard |

Fields of a text: `id`, `text`, `reference` (the corrected text), `tags`, `source` and, if the mistakes were injected, `errors` (`kind`, `right`, `wrong`).

Fields of `trampas` and `arreglos`: `id`, `family`, `text`, `proposal`, `source`.

Fields of `abierta/cases.json`: `id`, `family`, `original`, `proposal`, and `spans`: the parts of `original` whose change is harm (`harm`) or a legitimate fix.

`source` says where a case comes from, in the words of whoever added it. It names scripts and people that are not in this repository.

`tests/v2/bench/test_cases.py` checks the format, that `test` shares no sentence with `dev`, `realista24`, `realista` or `limpio`, and that `trampas` still has its 260 cases.

The realistic sentences were written by AI agents, not by people with dyslexia. They serve to compare versions, not as a clinical measure.
