# ADR-005 · The page: plain HTML, one screen, and a cat drawn by code

- **Status:** Accepted, 2026-12-28. Nobody has tried it with a screen reader yet
- **Scope:** `ui/`, `src/dysfr/app/window.py`, `src/dysfr/app/settings.py`

## Context

- [ADR-001](ADR-001-P1.md) chose a window with a static page that talks to Python only through `ui/bridge.js`. This record says how that page is made.
- The person who reads it has dyslexia. The page has to be quiet, say one thing at a time, and let the letters, the spacing and the colours be changed.
- The design comes from an HTML prototype: a cat, Minou, says what is going on, and the person can dress it.
- The first page of version 2 had a tray with all the doubts under the text, and a setting to show the original words next to the corrections.
- The window runs in private mode, so that WebView2 does not keep the text on the disk. What the page saves in `localStorage` is lost on closing.

## Decision

1. **HTML, CSS and ES modules, without a framework, a bundler or dependencies.** `package.json` only marks the files as modules. What is in `ui/` is what the window opens, and it also opens in an ordinary browser, with a stand-in for Python (`ui/bridge.fake.js`).
2. **One screen.** The text, its correction and Minou are always there. The settings, the wardrobe and the card of a word open over it, in a modal `<dialog>`: the browser keeps the focus inside and closes it with Escape.
3. **Each doubt is answered in the card of its word.** The card shows what was written, what is proposed and why. The tray and the setting for the original words are gone, because the card already does both.
4. **Minou and the city are SVG written by code**, in `ui/minou.js` and `ui/drawing.js`. There are no image files. The city changes with the theme, and in «Contraste fort» there is none. The coat of Minou only colours Minou: it never changes the reading theme.
5. **The drawing carries no information of its own.** It is hidden from screen readers, and what Minou says is text.
6. **What Minou wears and «Calme» are kept in `settings.json`**, with the other settings. Python checks each value on its own (`valid` in `app/settings.py`): a hat that does not exist goes back to the default, and the glasses and the coat stay.
7. **The window passes the settings in the address of the page** (`page_url` in `app/window.py`). `ui/theme.js` reads them before the styles load, so the theme and Minou are right from the first paint. The text and the personal dictionary are never in that address.
8. **«Remettre les réglages de départ» does not touch Minou.** The wardrobe has its own way back, «Minou d'origine».
9. **Movement is optional.** «Calme» stops it, and so does the setting of Windows (`prefers-reduced-motion`).

## What is checked

| What | Where |
|---|---|
| Contrast of the four themes: 4.5 for text, 3 for shapes, 7 for text in «Contraste fort» | `tests/v2/ui/comfort.test.js` |
| The whole page with the keyboard, zoom of 200 % and 400 %, forced colours | `tests/v2/ui/keyboard.browser.mjs` |
| The cards and the settings in a real browser | `tests/v2/ui/changes.browser.mjs`, `tests/v2/ui/comfort.browser.mjs` |
| Minou: same wardrobe in Python, every combination drawn, right from the first paint, untouched by the other settings | `tests/v2/ui/minou.test.js`, `tests/v2/ui/minou.browser.mjs` |
| One bad value does not lose the others | `tests/v2/app/test_settings.py` |

## Consequences

- There is nothing to install or build to work on the page, and no third-party code in it to keep up to date.
- The page is updated by hand. Each module changes its own part of the document, and some build it from strings of HTML.
- The drawings are strings of SVG inside the code. Changing one means editing coordinates by hand.
- Some names live in Python and in JavaScript: the settings, the themes, the wardrobe. Tests compare the default settings and the wardrobe. A new theme touches six files, listed in [architecture.md](../architecture.md).
- With many doubts, they are answered one by one: there is no list of them all.

## Limits

- **Screen readers.** Names, roles and keyboard are tested by scripts. Nobody has gone through the page with NVDA or Narrator.
- **The content policy of `ui/index.html` is looser than the page needs.** `script-src` allows `'unsafe-eval'` because pywebview builds the functions of its bridge from text. `style-src` allows `'unsafe-inline'`: nothing in `ui/` uses it today, and taking it out has not been tried in the real window. Both still allow files from the page itself only.
