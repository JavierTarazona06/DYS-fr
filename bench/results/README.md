# Saved results

| File | What it is | Made with |
|---|---|---|
| `v01.json` | The baseline: the light mode of 0.1 (LanguageTool, spaCy and its final gate), marked by the same evaluator as version 2. Only texts | see below |
| `e1/base.json` | The first complete corrector of version 2, over all the texts and the known pairs. No later version may be worse, file by file | `python -m bench` |
| `e1/perf_source.json` | Time, memory and processes left, running from source | `python -m bench.perf` |
| `e1/install_test.json` | An early test installer: install, upgrade and remove. Its `note` says under which conditions | `install_test.py` |
| `e1/openings.json` | Six starts of the packaged program, one by one, and their median | `python -m bench.perf --app … --openings 6` |
| `e2/quality.json` | The same as `base.json`, for the version of [the audit](../../docs/audit-2.0.md) | `python -m bench` |
| `e2/installed.json` | The installed program of that audit: size, starts, times, memory, connections and what stays on the disk | `python -m bench.audit` |
| `ai/program.json` | The program with the new page and the AI, not installed: starts, times, memory, connections and what stays on the disk. The quality did not change: it is that of `e2/quality.json` | `bench.perf`, `bench.audit --app` and `smoke_test_v2.py` |

The quality with the optional AI is not here: it is in [ADR-004](../../docs/adr/ADR-004-P4.md).

## Reading the files of the bench

They have no dates and no times: if the code and LanguageTool do not change, the file comes out the same, byte by byte. `texts` has one block per file of the [corpus](../cases/README.md), and `pairs` one for `trampas` and one for `arreglos`.

| Key | Meaning |
|---|---|
| `wrong_before`, `wrong_after` | words and signs to touch to reach the reference, before and after correcting |
| `added`, `removed` | words that the corrector added or deleted and the reference did not |
| `changed_clean` | correct texts that were changed |
| `untouched_with_errors` | texts with mistakes that came back the same |
| `doubts`, `doubts_right` | changes only offered, and how many of them were right |
| `damaged` | words that were right and were changed |
| `precision`, `recall`, `f05` | changes that were right, among those made and among those needed, and both together (F0.5 gives more weight to the first) |
| `h4_historic` | the old measure of 0.1, in which LanguageTool marks its own exam. Only in `v01.json`; it decides nothing |

In `pairs`, `changed` counts the cases where something was applied, `whole` those where the whole proposal was, and `apply`, `doubt` and `refuse` the worst verdict of each case.

The files of `bench.perf` and `bench.audit` do have times, and say on which machine they were taken.

## Repeating the baseline

The adapter that measured 0.1 was retired with the code of 0.1. To measure it again, go back to commit `821b8a1`, with the packages of 0.1 installed:

```powershell
python -m bench --pipeline bench.legacy_adapter:v01 --h4 --out bench/results/v01.json
```
