# Business rules

What DYS-fr promises, rule by rule, and what version 2 really does. Where a rule and the code disagree, **the status column is the truth about the product**.

The 71 rules (A1 to H16) keep the numbers they had in 0.1. Where each came from, and how 0.1 stood, is in [archive/business-rules-0.1.md](archive/business-rules-0.1.md). Section K is new. What is missing is in [TODO.md](TODO.md).

Checked on 2026-12-28 against the branch `v2` (`2f5f5ae`), with the real engine. Paths are relative to `src/dysfr/`, unless they start with another folder. «Bench» is `python -m bench --pipeline dysfr.app.build:ready`.

| Status | Meaning |
|---|---|
| **Holds** | The code enforces it, and a test or a measure shows it |
| **Holds otherwise** | Its aim is met in another way than the rule describes |
| **Partial** | In some cases only |
| **Replaced** | Another rule or decision covers its aim |
| **With the AI** | Only makes sense with the optional AI ([ADR-004](adr/ADR-004-P4.md)) |
| **Missing** | Not built |
| **Not met** | Measured, and it falls short |
| **Not software** | A study or a budget |

## A. Nothing is added

Every correction is an `Edit` over the original text, and `judge_all` (`core/guards.py`) applies it, offers it as a doubt or refuses it. There is no other way into the text.

| # | Rule | Status | How |
|---|---|---|---|
| A1 | The corrected text has no new information | **Holds** | 0 words added and 0 deleted in the 294 texts of the bench; 0 of 260 known harmful changes applied; 0 of 277 in the sealed exam ([ADR-003](adr/ADR-003-P3.md)) |
| A2 | No entity that was not in the text | **Holds** | A capital nobody wrote is only offered, or refused (`new_name`) |
| A3 | No new or changed figure or date | **Holds** | Anything with a figure is protected (`core/protect.py`). Numbers in words are at most a doubt |
| A4 | Names are not invented or changed | **Holds** | Whatever may be a name is a doubt. 0 names damaged in 55 sentences written for this |
| A5 | No new noun, verb, adjective or adverb | **Holds** | Refused (`adds_word`) |
| A6 | No new connector («En effet») | **Holds** | Same as A5 |
| A7 | No paraphrase longer than 15 % | **Replaced** | By A5: the limit is zero words |
| A8 | At most 10–12 % of new words | **Replaced** | By A5 |
| A9 | At most 10–15 % of new words | **Replaced** | By A5 |
| A10 | A replacement adds one token at most | **Replaced** | By A5. Joining and cutting is allowed only with the letters that were written: «jai» → «j'ai» |
| A11 | Only replacements from a list of allowed words | **Replaced** | By the three verdicts |
| A12 | No synonyms; same verb and tense | **Holds** | Between two words that exist, a change is applied only when it removes a certain grammar problem of the sentence. A misspelt verb can still get the wrong ending: «ki vien» → «qui viens» (TODO, C-3) |
| A13 | Same register; no summary, no explanation | **Holds** | Nothing is rewritten |

## B. It does not do the homework

| # | Rule | Status | How |
|---|---|---|---|
| B1 | An incomplete sentence («le .. de ..») comes back incomplete | **Holds** | «..», «…» and «___» are protected. The client's own sentence comes back identical |
| B2 | The marks that hide names are copied exactly | **Replaced** | Names are no longer hidden behind marks: they are protected where they are |

## C. What it may change

| # | Rule | Status | How |
|---|---|---|---|
| C1 | Spelling, accents, elisions, French punctuation and its narrow spaces | **Partial** | Done by LanguageTool. It adds the space missing before «? ! :», and leaves an ordinary space as it is |
| C2 | Cut a sentence of more than 30–35 words in two | **Missing** | Sentences are never cut nor joined |
| C3 | Minimal reordering | **Replaced** | Decided on 2026-09-08: words are never moved |
| C4 | Homophones (et/est, a/à, ou/où…) only when the grammar asks for it | **Holds otherwise** | `core/grammar.py` looks for a problem that the change removes. Without one, it is a doubt. Known gap: «ou» → «où» |
| C5 | Letters written in the wrong order | **Holds** | «cniéma» → «cinéma», «soeru» → «sœur» |
| C6 | Repeated words and missing accents are always corrected | **Partial** | Accents, yes, when the word without it does not exist. A repeated word is offered: «très très» may be on purpose |
| C7 | No invented or very rare words | **Holds** | What is not in the dictionary of LanguageTool is refused (`not_a_word`), and rare words go last |
| C8 | Only safe categories of LanguageTool | **Holds otherwise** | Style, facts and two harmful rules are dropped in `engines/lt/matches.py`; the rest goes through the guard |
| C9 | When something fails, the text comes back as it was | **Holds** | Status `failed` and a message. With several paragraphs, only the ones that failed stay as they were (`partial`) |
| C10 | Three levels: Fidèle, Équilibré, Plus simple | **Partial** | The first two. «Plus simple» needs C2. In Fidèle, «sui» is only offered (TODO, C-1) |
| C11 | Personal dictionary | **Holds** | «Ne plus jamais corriger», and a list in the settings (`dictionary.txt`) |

## D. The second stage

| # | Rule | Status | How |
|---|---|---|---|
| D1 | Fixed order: LanguageTool, model, LanguageTool | **Replaced** | LanguageTool first, on the screen at once. Then the AI, if the person turned it on, sentence by sentence and through the same guard (`core/pipeline.py`, `advanced`). It runs in its own thread, so a new text never waits for it |
| D2 | If the model makes it worse, back to LanguageTool | **Holds** | The first result stays when the AI adds nothing, fails or is off. What only the AI proposes and the guard doubts is offered, never applied; what LanguageTool proposed as well is applied, except a possible name or an accent that makes another word |
| D3 | Mistral, or Gemma when memory is short, without asking | **Replaced** | Gemma 4 E2B, optional, off until the person downloads it and turns it on ([ADR-004](adr/ADR-004-P4.md)). Mistral was slower and worse. **It was promised to the client** (TODO, U-3) |
| D4 | At most five hints for the model | **Replaced** | The model gets no hints |
| D5 | A local journal of what the guard refused | **Partial** | The window receives how many and does not show it. The corrections themselves stay in memory, because they quote the text |

## E. Easy to read

| # | Rule | Status | How |
|---|---|---|---|
| E1 | Lexend, Atkinson Hyperlegible and OpenDyslexic | **Holds** | The three travel with DYS-fr, regular and bold, with their licences (`ui/fonts/`). Lexend is the first choice; Verdana can also be chosen |
| E2 | Size of the text | **Holds** | 14 to 40 px |
| E3 | Space between lines | **Holds** | 1.2 to 3; also between letters and between words |
| E4 | High contrast | **Holds** | One of four themes. The four meet WCAG AA, this one AAA for the text; the high contrast of Windows is respected |
| E5 | Focus mode, without distractions | **Replaced** | There is one screen. «Calme» stops everything that moves on it, and so does the setting of Windows |
| E6 | Additions underlined, deletions struck through | **Holds otherwise** | Solid line for what changed, dashed line and «?» for doubts. The original word is in the card of each change, with a button to keep it. A word that goes away stays in its place, struck through |
| E7 | The window says that no data leaves the computer | **Holds** | «Ton texte reste sur ton ordinateur.», always at the top |
| E8 | One screen: text, one button, result | **Holds** | `ui/index.html` |
| E9 | Progress bar and speed profiles | **Replaced** | A page takes a second; a line of text says what is going on |
| E10 | All the texts for the person in French, in one place | **Holds otherwise** | All in French, speaking to «tu». Each one is in the module that shows it, and the reasons in `core/reasons.py` |

## F. Offline and private

| # | Rule | Status | How |
|---|---|---|---|
| F1 | It works without Internet and sends nothing | **Holds** | Only `127.0.0.1`. WebView2, which calls Microsoft on its own, starts without name resolution and without the sign-in of Edge (`OFFLINE` in `app/window.py`, `smoke_test_v2.py`). To check again with each new WebView2: see ADR-001. One exception, and the person starts it: the button that downloads the AI asks huggingface.co for one file and says nothing about them (`app/models.py`) |
| F2 | No account | **Holds** | |
| F3 | Nothing else to install | **Holds otherwise** | Java and LanguageTool travel inside. WebView2 comes with Windows 11 and with up-to-date Windows 10; when it is missing, the installer says so |
| F4 | Downloads are never part of a correction | **Holds** | 2.0 downloads nothing |

## G. Speed and memory

Measured from source on a Ryzen 7 with 15.4 GB of RAM (`bench/results/e1/`). A modest computer is still to be tried (TODO, V-2).

| # | Rule | Status | How |
|---|---|---|---|
| G1 | One or two sentences in less than 1 s | **Holds** | 0.12 s, 95 % within 0.25 s |
| G2 | A paragraph with the model in 5–8 s | **With the AI** | Without it, 114 words take 0.5 s and 345 words 0.95 s |
| G3 | Memory of Mistral | **Replaced** | Mistral is no longer used |
| G4 | 6 GB of free memory and 5 GB of disk | **Replaced** | About 0.5 GB of memory without the window, and 155 MB of disk |
| G5 | Length and temperature of the model | **Holds** | Temperature 0 and a fixed seed; the answer may be half as long again as the sentence, and one cut short is thrown away |
| G6 | Time limit of 120 s for Ollama | **Replaced** | Ollama is no longer used. LanguageTool has 30 s per request |
| G7 | LanguageTool in 256 MB of heap | **Holds** | `engines/lt/server.py` |
| G8 | As many threads as physical cores | **With the AI** | |
| G9 | Context of 1024–2048 for the model | **With the AI** | |
| G10 | 50–71 h of work for the first version | **Not software** | |

## H. How quality is checked

| # | Rule | Status | How |
|---|---|---|---|
| H1 | 25–40 texts with mistakes | **Holds otherwise** | 30 to adjust and 30 that nobody adjusts with, in `bench/cases/`. The mistakes are simulated |
| H2 | 20–30 typical sentences | **Holds otherwise** | 24 and 72, written by agents |
| H3 | 0 additions | **Holds** | In every file of the bench, counting any word and not only names and figures |
| H4 | At least 80 % fewer mistakes | **Not met** | Against the correct text: 71 % in `dev`, 73 % in `test`, 78 % in `realista24`. Counting what LanguageTool still sees, as 0.1 did: 82 % and 78 % |
| H5 | Sentences of 30–35 words at most | **Replaced** | The length of the sentences does not change (C2) |
| H6 | The text becomes more readable | **Not met** | Without C2 there is nothing to improve |
| H7 | 6–8 people with dyslexia give it 4 out of 5 | **Not software** | Still to be done, and needed before calling 2.0 final |
| H8 | A correct text comes back identical | **Holds** | 104 of 104 |
| H9 | Names are never changed | **Holds** | As A4 |
| H10 | Short sentences do not grow | **Holds** | As A5 |
| H11 | Links and acronyms stay | **Holds** | Links, addresses and labels are protected, and checked with the bench file `raros`; «CAF» and «SMS», by hand |
| H12 | The model: marks, fall-back, lack of memory | **With the AI** | The fall-back is tested with a stand-in model |
| H13 | Unit tests of the engine and the guard | **Holds** | `tests/v2/` |
| H14 | Installed and open in one click | **Holds otherwise** | A French wizard, without an administrator, 18 s. It takes more than one click |
| H15 | Figures, dates and names identical; blanks not filled | **Holds** | As A3, A4 and B1 |
| H16 | Changes visible, and offline | **Holds** | As E6 and F1 |

## K. What version 2 adds

| # | Rule | How |
|---|---|---|
| K1 | When it is not sure, it asks and does not touch the text | The verdict «doubt», shown apart |
| K2 | Every change says why, in one short sentence without grammar terms | `core/reasons.py`; a reason without its sentence fails a test |
| K3 | What the person decided is not changed by a later result | `ui/session.js` |
| K4 | The text is never written to the disk | A sentence written for the test was in 0 files after closing the window of the pilot. To be repeated with the installer (E2) |
| K5 | Closing leaves nothing running, even when the program is killed | A job object of Windows: 0 processes after 50 closings and 4 kills, also with the pilot |
| K6 | Everything can be done with the keyboard | `tests/v2/ui/keyboard.browser.mjs`. With a screen reader it is **not tried yet** (TODO, V-3) |
| K7 | The corrected text can be listened to | Only with French voices of Windows, which work offline (`ui/speech.js`) |
| K8 | A cut in the power does not lose the settings | They are written apart and swapped at the end (`app/settings.py`) |
| K9 | Minou, the cat of the page, stays as the person dressed it | Three settings more (`pet_glasses`, `pet_hat`, `pet_coat`), in `settings.json` and in the first paint of the window. «Remettre les réglages de départ» does not touch them |

## Summary

Of the 71 rules, **40 hold** (8 of them in another way than they were written), 14 have been replaced, 8 only make sense with a model, 4 hold in part, 1 is missing (C2), 2 are measured and not met (H4 and H6), and 2 are not software.

The two gaps a client would notice are the model that was promised (D3) and the sentences that are not cut (C2, C10 and H6).
