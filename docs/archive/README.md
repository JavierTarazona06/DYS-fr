# Archive

These documents are **historical intent, not specification**. They describe what DYS-fr
was planned to be between October and November 2025. The product diverged from them
during the implementation work that followed, and they contradict each other on several
points (thresholds, whether reordering is allowed, which model is the default).

The second table holds the documents of version 0.1 (Streamlit, spaCy, Mistral), archived when version 2
replaced it. They were true for 0.1, and they work with the code of the tag `v1-final`. Their links to
other files are the ones they had then.

They are kept because they record *why* the product took the shape it did, and because
they are the source of the rules catalogued in [../business-rules.md](../business-rules.md).

**Do not treat anything in this folder as a current requirement.** For what the product
actually does today, read [../business-rules.md](../business-rules.md). For what is still
open, read [../TODO.md](../TODO.md).

| File | Language | Was |
|---|---|---|
| `Conception French Version.md` | French | Overall design: architecture, module layout, UI, QA plan, effort budget |
| `Moteur DYS fr.md` | French | Correction-engine rules: allowed edits, guardrails, intervention levels |
| `QA fr.md` | French | QA acceptance criteria and adversarial tests |
| `MistralTasks.md` | Spanish | Local-LLM implementation notes and prompt drafts |
| `Ideas prompt.txt` | French | Drafts of the prompt for the model |
| `porposals.md` | Spanish | Later analysis of runtime problems; partly stale (its claim about the default model is wrong) |

| File | Was, in 0.1 | Now |
|---|---|---|
| `business-rules-0.1.md` | The 71 rules with their source, and the contradictions between sources | [../business-rules.md](../business-rules.md) |
| `TODO-0.1.md` | Defects, verification runs and decisions. The code of version 2 quotes some of its numbers (`TODO-10`, `TODO-15`) | [../TODO.md](../TODO.md) |
| `completion-plan.md` | Plan to finish 0.1, with the options to sign the installer | The plan of version 2 is not in the repository |
| `installation.md`, `Running_Tests.md` | Set up and tests | [../development.md](../development.md) |
| `windows_distribution.md`, `windows_release_checklist.md` | Packaging and release | [../../packaging/v2/windows/README.md](../../packaging/v2/windows/README.md), [../release-checklist.md](../release-checklist.md) |
| `tools/` | Notes about Mistral and spaCy | Neither is used |

The client-facing deliverable, `../Conception French Version Client/`, is **not** archived:
it is the only record of what was promised to the client.
