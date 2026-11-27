// Draws the corrections: marks in the text, a card for each word and the tray of doubts.
import { overlaps } from "./session.js";

/** @typedef {import("./session.js").Item} Item */

const WHY = {
  ortografia: "Ce mot ne s’écrit pas comme ça.",
  homofono: "Ces mots se prononcent pareil, mais ne s’écrivent pas pareil.",
  concordancia: "Ce mot s’accorde avec un autre mot de la phrase.",
  acento: "L’accent manque, ou ce n’est pas le bon.",
  puntuacion: "La ponctuation est à corriger ici.",
  segmentacion: "Les mots sont mal séparés.",
};
const SAY = {
  hint: "Cliquez sur un mot souligné pour le changer.",
  hintKeys: "Flèches : mot suivant. Entrée : changer ce mot.",
  keys: "Flèches gauche et droite : passer d’un mot souligné à l’autre. Entrée : ouvrir.",
  originals: "Montrer aussi mes mots d’origine",
  choose: "Choisissez le mot :",
  always: (word) => `Ne plus jamais corriger « ${word} »`,
  close: "Fermer",
  doubts: (n) => (n === 1 ? "1 mot à vérifier" : `${n} mots à vérifier`),
  doubtsHelp: "Ces mots existent, mais ce n’est peut-être pas ceux que vous vouliez. Rien ne change sans vous.",
  kept: (word) => (word ? `Votre mot « ${word} » est gardé.` : "Rien n’est ajouté."),
  put: (word) => (word ? `« ${word} » est dans le texte.` : "Le mot est enlevé."),
  moved: "Cette correction vient de changer. Regardez-la de nouveau.",
  learnt: (word) => `« ${word} » est dans votre dictionnaire. Il ne sera plus corrigé.`,
  notLearnt: "Le mot est gardé ici, mais le dictionnaire n’a pas pu être enregistré.",
};
const MOST = 5;     // more words to choose from is harder, not better

/** The words offered for one correction, the person's own always last. */
export function options({ edit, group, choice }) {
  const { original, replacement, alternatives } = edit;
  const now = choice === undefined ? (group === "applied" ? replacement : undefined) : choice ?? original;
  const words = [...new Set([replacement, ...(typeof choice === "string" ? [choice] : []), ...alternatives])];
  return [
    ...words.filter((word) => word !== original).slice(0, MOST).map((word) => (
      { choice: word, label: word || `Enlever « ${original} »`, pressed: word === now })),
    { choice: null, label: original ? `Garder mon mot : ${original}` : "Ne rien ajouter", pressed: now === original },
  ];
}

/** @param {Item} item */
export function kindOf({ group, choice }) {
  if (choice === undefined) return group === "applied" ? "corrected" : "doubt";
  return choice === null ? "kept" : "corrected";
}

export function describe(item) {
  const { original } = item.edit;
  return {
    corrected: original ? `corrigé, vous aviez écrit ${original}` : "ajouté",
    doubt: "à vérifier",
    kept: "votre mot, gardé",
  }[kindOf(item)];
}

/** The words around a doubt, cut between words. */
export function around(text, { start, end }, room = 28) {
  const line = [text.lastIndexOf("\n", start - 1) + 1, text.indexOf("\n", end)];
  if (line[1] < 0) line[1] = text.length;
  let from = Math.max(line[0], start - room);
  let to = Math.min(line[1], end + room);
  if (from > line[0]) from = Math.min(start, text.indexOf(" ", from) + 1 || start);
  if (to < line[1]) to = Math.max(end, text.lastIndexOf(" ", to));
  return {
    before: (from > line[0] ? "… " : "") + text.slice(from, start),
    after: text.slice(end, to) + (to < line[1] ? " …" : ""),
  };
}

/** Single words can go to the dictionary; "par ce que" or a comma cannot. */
export const learnable = (word) => /^[\p{L}\p{M}'’-]+$/u.test(word);

/** The item to decide on, although a better sentence may have arrived with the card open. */
export function current(items, item, choice) {
  return items.find((i) => i === item)
    ?? items.find((i) => i.edit.start === item.edit.start && i.edit.end === item.edit.end)
    ?? (choice === null ? items.find((i) => overlaps(i.edit, item.edit)) : undefined);
}

function make(tag, props = {}, ...children) {
  const { dataset, aria, ...rest } = props;
  const element = Object.assign(document.createElement(tag), rest);
  Object.assign(element.dataset, dataset);
  for (const [name, value] of Object.entries(aria ?? {})) element.setAttribute(name === "role" ? name : `aria-${name}`, value);
  element.append(...children);
  return element;
}

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { session, elements: { result, changes } } = app;
  let marks = [];             // [{item, element}] in reading order
  let here = 0;               // the only mark that Tab reaches; the arrows move it
  let opened = null;          // item of the open card
  let late = false;           // something arrived while the card was open

  const hint = make("p", { className: "hint", id: "changes-hint", textContent: SAY.hint, hidden: true });
  const originals = make("input", { type: "checkbox", id: "originals" });
  const originalsLine = make("label", { className: "check", hidden: true }, originals, ` ${SAY.originals}`);
  const tray = make("section", { className: "tray", hidden: true, aria: { labelledby: "tray-title" } });
  const card = make("div", { id: "card", popover: "auto", aria: { role: "dialog", labelledby: "card-title" } });
  result.before(hint);
  result.tabIndex = -1;
  result.setAttribute("role", "group");
  result.setAttribute("aria-labelledby", "result-title");
  changes.append(originalsLine, tray);
  document.body.append(card);

  const buttons = (item, done) => options(item).map(({ choice, label, pressed }) => make("button", {
    type: "button", className: choice === null ? "own" : "word", textContent: label, aria: { pressed },
    onclick: () => decide(item, choice, done),
  }));

  function decide(item, choice, done) {
    const target = session.shown && current(session.shown.items, item, choice);
    if (target) {
      app.say(choice === null ? SAY.kept(item.edit.original) : SAY.put(choice));
      session.decide(target, choice);
    } else if (choice !== null) {
      app.say(SAY.moved);
    }
    done();
  }

  async function learn(item, done) {
    const word = item.edit.original;
    for (const other of session.shown.items.filter((i) => i.edit.original.toLowerCase() === word.toLowerCase())) session.decide(other, null);
    done();
    try {
      await (await app.ready).dictionary_add(word);
      app.say(SAY.learnt(word));
    } catch {
      app.say(SAY.notLearnt);
    }
  }

  function focusMark(index) {
    if (!marks.length) return result.focus();
    here = Math.max(0, Math.min(index, marks.length - 1));
    marks.forEach(({ element }, i) => { element.tabIndex = i === here ? 0 : -1; });
    marks[here].element.focus();
  }

  function openCard(index) {
    const { item, element } = marks[index];
    const { original, replacement, kind, explanation } = item.edit;
    here = index;
    opened = item;
    const done = () => { card.hidePopover(); focusMark(here); };
    const head = make("h3", { id: "card-title" });
    if (original) head.append(make("del", { textContent: original }));
    if (original && replacement) head.append(make("span", { textContent: " → ", aria: { hidden: "true" } }));
    if (replacement) head.append(make("ins", { textContent: replacement }));
    const more = learnable(original)
      ? [make("button", { type: "button", className: "quiet", textContent: SAY.always(original), onclick: () => learn(item, done) })] : [];
    card.replaceChildren(head, make("p", { textContent: explanation || WHY[kind] || "" }), make("p", { className: "hint", textContent: SAY.choose }),
      make("div", { className: "words" }, ...buttons(item, done)),
      make("div", { className: "more" }, ...more, make("button", { type: "button", className: "quiet", textContent: SAY.close, onclick: done })));
    card.showPopover();
    place(element);
    card.querySelector("[aria-pressed=true], button").focus();
  }

  /** Under the word, or over it when there is no room. */
  function place(element) {
    const word = element.getClientRects()[0] ?? element.getBoundingClientRect();
    const { width, height } = card.getBoundingClientRect();
    const below = word.bottom + 8;
    card.style.left = `${Math.max(8, Math.min(word.left, document.documentElement.clientWidth - width - 8))}px`;
    card.style.top = `${below + height <= innerHeight - 8 ? below : Math.max(8, word.top - height - 8)}px`;
  }

  card.addEventListener("toggle", (event) => {
    if (event.newState !== "closed") return;
    const inside = card.contains(document.activeElement) || document.activeElement === document.body;
    opened = null;
    if (late) draw();
    if (inside) focusMark(here);
  });
  addEventListener("resize", () => opened && card.hidePopover());
  // Tab past either end goes back to the word, instead of leaving the card open over the page.
  card.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const all = card.querySelectorAll("button");
    if (document.activeElement !== all[event.shiftKey ? 0 : all.length - 1]) return;
    event.preventDefault();
    card.hidePopover();
    focusMark(here);
  });

  result.addEventListener("click", ({ target }) => {
    const index = marks.findIndex(({ element }) => element.contains(target));
    if (index >= 0 && getSelection().isCollapsed) openCard(index);
  });
  // Only the text: with its look, Word would also paste the background, the size and the underlines.
  result.addEventListener("copy", (event) => {
    const selection = getSelection();
    if (selection.isCollapsed) return;
    const piece = selection.getRangeAt(0).cloneContents();
    for (const old of piece.querySelectorAll("del")) {
      if (old.nextSibling?.data === " ") old.nextSibling.remove();
      old.remove();
    }
    event.clipboardData.setData("text/plain", piece.textContent.replaceAll("\n", "\r\n"));   // as Windows writes them, and « Copier » too
    event.preventDefault();
  });
  result.addEventListener("keydown", (event) => {
    if (event.ctrlKey && event.key.toLowerCase() === "a") {   // this text, not the whole page
      getSelection().selectAllChildren(result);
      event.preventDefault();
      return;
    }
    if (!marks.some(({ element }) => element === event.target)) return;
    const go = { ArrowRight: here + 1, ArrowDown: here + 1, ArrowLeft: here - 1, ArrowUp: here - 1, Home: 0, End: marks.length - 1 }[event.key];
    if (go !== undefined) focusMark(go);
    else if ((event.key === "Enter" && !event.ctrlKey) || event.key === " ") openCard(here);
    else return;
    event.preventDefault();
  });
  result.addEventListener("focusin", ({ target }) => {
    const index = marks.findIndex(({ element }) => element === target);
    if (index >= 0) here = index;
    hint.textContent = target.matches(".mark:focus-visible") ? SAY.hintKeys : SAY.hint;
  });
  result.addEventListener("focusout", () => { hint.textContent = SAY.hint; });
  originals.addEventListener("change", () => draw());

  function mark(item, original, word) {
    const kind = kindOf(item);
    const element = make("span", { className: `mark ${kind}`, tabIndex: -1, aria: { role: "button", haspopup: "dialog", description: describe(item) } });
    if (original && word !== original && (originals.checked || !word)) element.append(make("del", { textContent: original }), word && originals.checked ? " " : "");
    if (word) element.append(word);
    return element;
  }

  function draw() {
    late = false;
    const focused = result.contains(document.activeElement);
    marks = [];
    result.replaceChildren(...session.segments().map((piece) => {
      if (piece.type === "text") return piece.text;
      const element = mark(piece.item, piece.original, piece.current);
      marks.push({ item: piece.item, element });
      return element;
    }));
    here = Math.max(0, Math.min(here, marks.length - 1));
    if (marks.length) marks[here].element.tabIndex = 0;
    result.setAttribute("aria-description", marks.length ? SAY.keys : "");
    hint.hidden = originalsLine.hidden = !marks.length;
    if (focused) focusMark(here);
    drawTray();
  }

  function drawTray() {
    const doubts = session.shown.items.filter((item) => kindOf(item) === "doubt");
    const at = [...tray.querySelectorAll("li")].findIndex((line) => line.contains(document.activeElement));
    tray.hidden = !doubts.length;
    tray.replaceChildren(
      make("h3", { id: "tray-title", tabIndex: -1, textContent: SAY.doubts(doubts.length) }),
      make("p", { className: "hint", textContent: SAY.doubtsHelp }),
      make("ul", {}, ...doubts.map((item) => {
        const { before, after } = around(session.shown.text, item.edit);
        return make("li", {}, make("p", { className: "context" }, before, make("strong", { textContent: item.edit.original }), after),
          make("p", { className: "why", textContent: item.edit.explanation || WHY[item.edit.kind] || "" }),
          make("div", { className: "words", aria: { role: "group", label: `${SAY.choose} ${item.edit.original}` } }, ...buttons(item, () => {})));
      })));
    if (at < 0) return;                                     // after answering one, the next one is ready
    const next = tray.querySelectorAll("li")[Math.min(at, doubts.length - 1)];
    (next?.querySelector("button") ?? app.elements.copy).focus();
  }

  app.drawResult = () => {};                                // app.js calls it on every keystroke
  session.subscribe((what) => {
    if (what !== "result" && what !== "decision") return;
    if (!session.shown) return;
    if (opened && what === "result") late = true;           // never move a button under the pointer
    else draw();
  });
}
