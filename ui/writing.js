// Around the editor: how many words, the mode, the example, and a new text without losing the previous one.
import { icon } from "./drawing.js";

// With the real corrector: two corrections and a doubt.
export const EXAMPLE = "Cette nuit, mon chat a volé dan le ciel.\nDeux étoile brillent au bout de sa qeue\u00a0!";
const MODES = { equilibre: "Mode équilibré", fidele: "Mode fidèle" };

/** In French « ciel ! » is one word. */
export const countWords = (text) => text.split(/\s+/u).filter((piece) => /[\p{L}\p{N}]/u.test(piece)).length;

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { session, settings, elements: { editor, correct } } = app;
  const $ = (id) => document.getElementById(id);
  const button = $("example");
  let empty;

  function show() {
    const words = countWords(editor.value);
    $("count").textContent = `${words} ${words > 1 ? "mots" : "mot"}`;
    correct.disabled = !editor.value.trim();
    if (empty === !editor.value) return;
    empty = !editor.value;
    button.innerHTML = empty ? `${icon("book")}Essayer un exemple` : `${icon("page")}Nouveau texte`;
  }

  button.addEventListener("click", () => {
    if (!editor.value) {
      app.write(EXAMPLE);
      app.correct();
      return;
    }
    const before = editor.value;
    app.startAgain();
    editor.focus();
    if (before.trim() && before !== EXAMPLE) {
      app.offer("Reprendre mon texte", () => {
        app.write(before);
        app.say("");
        editor.focus();
      });
    }
  });
  settings.subscribe(({ level }) => { $("level").textContent = MODES[level]; });
  session.subscribe((what) => { if (what === "text") show(); });
  show();
}
