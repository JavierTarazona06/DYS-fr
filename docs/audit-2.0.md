# Audit of DYS-fr 2.0

The goals set before writing version 2, measured on the installed program, and what leaves the computer or stays on its disk.

## Today: the new page and the optional AI

2026-12-28, on the program built from commit `e43d199`, run from its folder without installing it. The audit of the installed program, of the same day and before the page and the AI, is [below](#the-audit-of-the-installed-program). The computer is the same. The data are in `bench/results/ai/program.json`.

**The quality without the AI is the same, figure by figure. The program is larger and slower to start: in one of the two rounds the first correction went over the limit of 12 s.** It has to be measured again on a quiet computer before publishing.

| | Limit | Audit | Now | |
|---|---|---|---|---|
| Window ready to write, median | ≤ 3 s | 2.32 s | **2.72 and 2.79 s**, two rounds of 6 starts; worst 3.22 | ✅ |
| From opening to the first correction, median | ≤ 12 s | 10.4 s | **12.3 s** with other programs working, **11.7 s** with the computer quieter; worst 15.0 | ⚠️ |
| 1–2 sentences, warm, p95 | ≤ 1 s | 0.17 s | **0.21 s** | ✅ |
| Page of ~300 words, median | ≤ 2 s | 0.75 s | **0.88 s** | ✅ |
| Program on the disk | ≤ 450 MB | 175.9 MB | **224.8 MB**: 51.9 are `llama-server` | ✅ |
| Installer | ≤ 250 MB | 104.5 MB | **122.0 MB** | ✅ |
| Known harmful changes applied | ≤ 1 of 260 | 0 | **0** | ✅ |
| Wrong words left in `realista24` | ≤ 40 of 103 | 23 | **23**; 12 with the AI | ✅ |
| Texts with valid fixes returned intact | 0 % | 1 of 157 | **1 of 157** | ❌ |
| Connections to another computer, five windows | 0 | 0 | **0** | ✅ |
| Files with the text, on the disk | 0 | 0 of 1,635 | **0 of 1,675** | ✅ |
| Processes left after closing or killing | 0 | 0 | **0** | ✅ |

**With the AI on**, in one run of the packaged program: ready 10.5 s after opening, first improved sentence 2.5 s after sending the text, 2.7 GB of memory for the whole application while it reads and 1.0 GB after turning it off (0.7 GB before). No connection outside and no process left. Its quality is measured in [ADR-004](adr/ADR-004-P4.md).

Not measured now:

- **The installer of today has not been run.** The last one that was, with the AI and the former page, installed in 14 s ([ADR-004](adr/ADR-004-P4.md)).
- **The full audit of privacy ran with the AI off.** With it on, only the connections, the processes and the sign-in of Edge were checked, in one window.
- **The download of the AI**, 2.8 GB from its button, has not been done from start to end.
- **The sealed exam** was not repeated. Its figures belong to the guard of `2f5f5ae`, which has changed by one rule since (`b64e517`).

## The audit of the installed program

2026-12-28, on the program of commit `2ecde72`: with the first page and without the AI.

**Every limit to publish holds except one**: 3 of 157 texts with mistakes come back unchanged, and in one of them the engine had a valid correction. Nothing connected to another computer, and the text was in no file.

### What was measured

- **The installer.** `DYS-fr-prueba-62a18e1-Setup.exe` (SHA-256 `06a1067892628ea4…fbee9b28`), the test build of commit `2ecde72`, with Temurin 21. The public one (`DYS-fr-2.0.0.dev0-62a18e1-Setup.exe`, SHA-256 `33cf4e5eb44f1eb9…`) was packed from the same frozen folder, under another product name. **It has never been run**: that day the computer had the 0.1 of its user.
- **The computer.** Windows 11, 16 threads, 15.4 GB of RAM with about 2 GB free, WebView2 159.0.4402.78. Other programs were open.
- **The commands.** `python -m bench.audit <Setup.exe>` for the program, twice with the same outcome; the second run is in `bench/results/e2/installed.json`. `python -m bench --pipeline dysfr.app.build:ready` with all the files and pairs, and `--out …`, with the engine that ships, in `bench/results/e2/quality.json`.

### The goals

| Goal | Limit to publish | Objective | Measured | Limit | Objective |
|---|---|---|---|---|---|
| Window ready to write | ≤ 3 s | ≤ 1.5 s | **2.32 s**, median of 6 starts; worst 2.82 | ✅ | ❌ |
| 1–2 sentences, warm, p95 | ≤ 1 s | ≤ 0.4 s | **0.17 s** (60 texts), until the result exists; drawing it is not included | ✅ | ✅ |
| Page of ~300 words | ≤ 2 s | ≤ 1 s | **0.75 s** median, 0.90 s p95 | ✅ | ✅ |
| From opening to the first correction | ≤ 12 s | ≤ 6 s | **10.4 s**, median of 6 with the window; worst 10.6 | ✅ | ❌ |
| Known harmful changes applied | ≤ 1 of 260 | 0 | **0 of 260** | ✅ | ✅ |
| Harm applied in the sealed half | ≤ 1 %, none critical | 0 | **0 of 277** | ✅ | ✅ |
| Reserved legitimate fixes applied | ≥ 80 % | ≥ 90 % | **84.2 %** of 272 | ✅ | ❌ |
| Reserved legitimate fixes refused | ≤ 3 % | ≤ 1 % | **0.4 %** | ✅ | ✅ |
| Wrong words left in `realista24`, without AI | ≤ 40 of 103 | ≤ 31 | **23** (0.1: 53) | ✅ | ✅ |
| Words added or removed | 0 | 0 | **0** in the 7 files | ✅ | ✅ |
| F0.5 against the correct text | ≥ 0.1 | ≥ 0.86 with AI | better than 0.1 in every file with mistakes (below) | ✅ | not measured: this program had no AI |
| Texts with valid fixes returned intact | 0 % | 0 % | **1 of 157** (0.6 %); 3 of 157 counting those without a valid proposal; 0 of 4 above 130 words | ❌ | ❌ |
| Installed size | ≤ 450 MB | ≤ 250 MB | **175.9 MB** | ✅ | ✅ |
| Installer | ≤ 250 MB | ≤ 150 MB | **104.5 MB** | ✅ | ✅ |
| Prerequisites or administrator | none | none | **none here**: installed per user, without elevation. Windows 10 without WebView2 was not tried | ✅ | ✅ |
| Processes left after closing, or after killing the program | 0 | 0 | **0**, in 0.1 s or less | ✅ | ✅ |

The known batteries (`trampas`, `realista24`…) were in sight while the corrector was written. The sealed half was not, so it is reported apart, and its number belongs to one version of the guard:

| Guard | Harm | Applied | In doubt | Refused |
|---|---|---|---|---|
| `e6ed1ab`, the one of ADR-003 | 0 of 277 | 83.8 % | 15.8 % | 0.4 % |
| **`2f5f5ae`, the one of this program** | **0 of 277** | **84.2 %** | 15.4 % | 0.4 % |

Both are the same cases, run once per version by a script that only gives totals. The first version of all, `a768d3c`, failed by one name; see [ADR-003](adr/ADR-003-P3.md).

#### Quality, file by file

| File | Wrong words before | Left by 0.1 | Left by 2.0 | F0.5 of 0.1 | F0.5 of 2.0 |
|---|---|---|---|---|---|
| `realista24` | 103 | 53 | **23** | 0.63 | **0.88** |
| `realista` | 340 | 236 | **146** | 0.53 | **0.74** |
| `dev` | 98 | 35 | **28** | 0.78 | **0.83** |
| `test` | 100 | 48 | **27** | 0.69 | **0.90** |
| `largos` | 85 | 58 | **26** | 0.67 | **0.88** |
| `raros` | 6 | 8 | **1** | 0.35 | **0.80** |
| `limpio` (104 correct texts) | 0 | 4 | **0** | — | — |

The engine that ships gives the same as the whole LanguageTool in all seven.

#### The goal that does not hold

All three are in `realista`:

- **r40**, «Les pirate on trouver le trésor caché sou le sable.» The valid «pirates» is offered as a doubt, next to two wrong proposals, so the text does not change by itself.
- **r68**, «On n'a tous mangé la même chose.» and **r71**, «C'est amis sont venus me voir.» The engine has no valid proposal, only a wrong one, and it stays a doubt.

Applying r40 alone means applying doubts, which is what keeps the harm at 0. No rule was adjusted for these three.

### Privacy

A sentence with a word that exists nowhere else was corrected in five windows in a row, with the same data, and once without a window.

| | Result |
|---|---|
| Connections to another computer | **0** in the five windows: new profile, used profile, killed, after the kill, and one open for 190 s |
| `oneauth.dll`, the sign-in of Edge | not loaded in any of the five |
| The word on the disk | in **0** of 1,635 files, in UTF-8, UTF-16 and base64: the data of DYS-fr, `%TEMP%`, crash dumps and the installed folder. None of them was unreadable |

**The audit found a leak, and it was fixed before these numbers.** From the second start with the same data, WebView2 connected to Microsoft about 3 s after opening. What it sent is not known. The cause and the fix are in [ADR-001](adr/ADR-001-P1.md).

**It can see what it says it does not find.** The same audit fails the installer of that morning: `oneauth.dll` and connections in 4 of 4 windows with a used profile. The scan finds the word when it is planted on purpose, and the watcher sees a connection that closes at once.

### What this does not prove

- **A later WebView2.** It updates itself, and the two names that keep its sign-in off are not documented. Run `python -m bench.audit` again with each version (V-6 in [TODO](TODO.md)).
- **With the network unplugged.** The connections were watched; the computer was not disconnected, because other people's work was using it.
- **UDP, the page file and compressed files** were not looked at.
- **Another computer.** Everything is from a fast one, and nothing was tried on a clean machine: see the [release checklist](release-checklist.md).
- **People with dyslexia.** No text of the bench was written by one.
