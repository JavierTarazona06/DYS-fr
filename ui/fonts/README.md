# Reading fonts: files pending

The three fonts have the SIL Open Font License, so they can travel inside DYS-fr. Nobody has allowed their download yet, so this folder is empty and the text is shown in Verdana, which comes with Windows.

| File to add | From |
| --- | --- |
| `Lexend.woff2` (variable weight) and its `OFL.txt` | <https://github.com/googlefonts/lexend> |
| `AtkinsonHyperlegible-Regular.woff2`, `AtkinsonHyperlegible-Bold.woff2` and `OFL.txt` | <https://github.com/googlefonts/atkinson-hyperlegible> |
| `OpenDyslexic-Regular.woff2`, `OpenDyslexic-Bold.woff2` and `OFL.txt` | <https://github.com/antijingoist/opendyslexic> |

Then add each file to its `@font-face` in `../styles/comfort.css`, after the `local()` names:

```css
src: local("Lexend"), local("Lexend Regular"), url("../fonts/Lexend.woff2") format("woff2");
```

Nothing else changes: the settings panel offers a font as soon as it loads. `tests/v2/ui/comfort.test.js` fails if a file is declared and missing, or present and not declared.
