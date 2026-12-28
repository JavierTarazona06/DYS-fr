# Reading fonts

The three fonts one can choose in the settings travel with DYS-fr, so they look the same on every computer and need no Internet. They have the SIL Open Font License 1.1, which allows it as long as each one keeps its `OFL.txt`.

| Folder | Font | Taken from |
| --- | --- | --- |
| `lexend/` | Lexend | <https://github.com/googlefonts/lexend>, commit `7894f02b2e7eabc48595f1d4eff3b17b48c6e651` |
| `atkinson/` | Atkinson Hyperlegible | <https://github.com/googlefonts/atkinson-hyperlegible>, commit `1cb311624b2ddf88e9e37873999d165a8cd28b46` |
| `opendyslexic/` | OpenDyslexic | <https://github.com/antijingoist/opendyslexic>, commit `1824da5c0e41dc3e13ffc7f3a636dcaf695d61b7` |

The files are the published ones, byte by byte: do not cut, convert or rename them. The licence asks for another name on any changed version, and `.gitattributes` keeps git from touching the line endings of the licences.

Each font has a regular and a bold file, declared at the top of `../styles/themes.css`. Lexend publishes no variable WOFF2. The fourth choice of the settings is Verdana, which Windows already has.

- `tests/v2/ui/comfort.test.js` fails if a file is declared and missing, present and not declared, without its regular or its bold, or without its licence. It also fails if a copy installed in Windows could be used instead (`local()`).
- `tests/v2/ui/comfort.browser.mjs` checks in a real Edge that the letters, accents, signs and figures of French are painted with a font of the page, in regular and in bold.
- A font that does not load is not offered (`loadable` in `ui/comfort.js`).
