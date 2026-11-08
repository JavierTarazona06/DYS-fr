# TODO

What is missing in version 2. The queue of 0.1, with its whole history, is in [archive/TODO-0.1.md](archive/TODO-0.1.md); the last section says what became of it.

When something is finished, delete it here and update its row in [business-rules.md](business-rules.md).

## Before publishing 2.0

| # | What | Why it waits |
|---|---|---|
| P-1 | Java of Eclipse Temurin 21 in the engine, and the comparison again ([ADR-002](adr/ADR-002-P2.md)) | Permission to download it. The one used now may not be distributed |
| P-2 | Choose a `LICENSE`, and ship the notices of LanguageTool (LGPL), its dictionary (MPL 2.0), Java, Python and pywebview | A decision of the authors |
| P-3 | Sign the program and the installer | A decision and a payment. Without it, Windows shows a warning, which the guide explains |
| P-4 | Files of the three reading fonts (E1) | Permission to download them. The steps are in `ui/fonts/README.md` |
| P-5 | The whole [release checklist](release-checklist.md) | A clean machine |

## Decisions of the user

- **U-1. Sentences that are too long** (C2, C10, H6). Version 2 never cuts them. It could point them out without touching them, which keeps the promise of adding nothing.
- **U-2. The model.** Trying more of them needs downloads: phase B of [ADR-004](adr/ADR-004-P4.md).
- **U-3. Tell the client about D3.** The proposal promised Mistral, and Gemma as a second choice. 2.0 has no model, and corrects better and faster than 0.1.

## Corrections

Found with the real engine on 2026-12-28.

- **C-1. A misspelt verb becomes another verb.** «Il fesait froid» → «Il ferait froid», «nous fesons» → «nous ferons», applied without asking. «faisait» is among the suggestions, but `core/sound.py` does not know that «fais-» before a vowel sounds like «fes-». (Task M7.)
- **C-2. In Fidèle, «Je sui» is only offered.** That level promises to correct the words that do not exist, and «sui» is in the dictionary, because of «sui generis». `_mends_unknown_word` in `core/pipeline.py` could count very rare words as unknown, as the guard already does.
- **C-3. The number of «l'».** «Nous l'avon mangéée» → «Nous l'avons mangées»: nothing in the sentence is plural.
- **C-4. «ki» before a verb.** «Il m'a di ki vien demin» → «Il m'a dit qui viens demain»: it wanted «qu'il vient».
- **C-5. A town in small letters.** «jhabite a bordeaux» → «J'habite à bordeaux», with the small letter and without a doubt.
- **C-6. «ou» → «où»** cannot be told apart without understanding the sentence. Known since the plan.

## Window

- **W-1. Say that the text stays on the computer** (E7). 0.1 did, and version 2 lost it.

## To be checked

- **V-1. Real clipboard.** Ctrl+C, Ctrl+V and «Copier» have been tried inside the page, not between programs.
- **V-2. A modest computer**: 8 GB of RAM, 4 cores. All the times are from a fast one.
- **V-3. Screen readers**: NVDA and Narrator. Names, roles and order have been looked at; nobody has listened to them.
- **V-4. Windows 10 without WebView2.**
- **V-5. People with dyslexia** (H7). No text of the bench was written by one.

## What became of the queue of 0.1

| 0.1 | In version 2 |
|---|---|
| TODO-4, 5, 7, 8 (settings of Mistral and Ollama) | Gone with their code |
| TODO-11 (neighbouring words rewritten into nonsense) | Fixed: «montrré commen» → «montré comment» |
| TODO-16 (a capital after a blank) | Fixed |
| TODO-18 (a one-letter word added) | Fixed: «Il fiat chaud» is not touched |
| TODO-19 (capitals the user wrote) | Fixed: «Luer fille» → «Leur fille», and «avon» is no longer a brand. What is left is C-3 |
| TODO-20 (80 % with one set of texts only) | Replaced by the bench, which compares with the correct text (H4) |
| REL-1 to REL-5 | Replaced by the release checklist |
| E1, E4, C10, C11, G1, H8, H10, H11 | Built; E1 and C10 in part |
| C2, H6, H7 | Still open, above |
