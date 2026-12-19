// Draws the corrections: marks in the text and a card for each word.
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
  empty: "Ton texte corrigé apparaîtra ici.",
  later: "Tu pourras choisir les mots à garder.",
  busy: "Je relis ton texte…",
  soon: "Encore un petit instant…",
  nothing: "Aucun mot à changer.",
  legend: { corrected: "Corrigé", doubt: "À vérifier", kept: "Gardé" },
  hintKeys: "Flèches : mot suivant. Entrée : ouvrir sa fiche.",
  keys: "Flèches gauche et droite : passer d’un mot souligné à l’autre. Entrée : ouvrir sa fiche.",
  always: (word) => `Ne plus jamais corriger « ${word} »`,
  kept: (word) => (word ? `Ton mot « ${word} » est gardé.` : "Rien n’est ajouté."),
  put: (word) => (word ? `Tu as choisi « ${word} ».` : "Le mot est enlevé."),
  moved: "Cette correction vient de changer. Regarde-la de nouveau.",
  learnt: (word) => `« ${word} » est dans ton dictionnaire. Il ne sera plus corrigé.`,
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
    { choice: null, label: original ? `Garder « ${original} »` : "Ne rien ajouter", pressed: now === original },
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
    corrected: original ? `corrigé, tu avais écrit ${original}` : "ajouté",
    doubt: "à vérifier",
    kept: "ton mot, gardé",
  }[kindOf(item)];
}

/** The heading of its card. A comma can be missing and a word can be too many. */
export function title(item) {
  const { original, replacement } = item.edit;
  const kind = kindOf(item);
  if (kind === "doubt") return original ? `Tu pensais à « ${original} » ?` : `Il manque « ${replacement} » ?`;
  if (kind === "kept") return original ? `Tu as gardé « ${original} »` : "Rien n’est ajouté";
  const word = item.choice ?? replacement;
  return !original ? `Ajouté : « ${word} »` : !word ? `Enlevé : « ${original} »` : `${original} → ${word}`;
}

/** Single words can go to the dictionary; "par ce que" or a comma cannot. */
export const learnable = (word) => /^[\p{L}\p{M}'’-]+$/u.test(word);

/** The item to decide on, although a better sentence may have arrived with the card open. */
export function current(items, item, choice) {
  return items.find((i) => i === item)
    ?? items.find((i) => i.edit.start === item.edit.start && i.edit.end === item.edit.end)
    ?? (choice === null ? items.find((i) => overlaps(i.edit, item.edit)) : undefined);
}

/**
 * What stays on the line of the word before, the text itself, and what stays with the word after: a line never begins
 * with the full stop of a corrected word, nor ends with its « l’ ».
 */
export function touching(text, before = true, after = true) {
  const head = before ? text.match(/^[\u00a0\u202f]?[^\s\p{L}\p{N}«(“]{0,3}/u)[0] : "";
  const rest = text.slice(head.length);
  const tail = after ? rest.match(/(?:(?<!\p{L})\p{L}{1,2}['’]|[«“][\u00a0\u202f]?|\(|)$/u)[0] : "";
  return [head, rest.slice(0, rest.length - tail.length), tail];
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
  const { session, elements: { result, legend } } = app;
  const $ = (id) => document.getElementById(id);
  const card = $("card");
  let marks = [];             // [{item, element}] in reading order
  let here = 0;               // the only mark that Tab reaches; the arrows move it
  let opened = null;          // item of the open card
  let late = false;           // something arrived while the card was open

  function decide(item, choice) {
    closeCard();
    const target = session.shown && current(session.shown.items, item, choice);
    if (target) {
      app.stopReading();
      app.say(choice === null ? SAY.kept(item.edit.original) : SAY.put(choice));
      session.decide(target, choice);
    } else if (choice !== null) {
      app.say(SAY.moved);
    }
  }

  async function learn(item) {
    const word = item.edit.original;
    closeCard();
    app.stopReading();
    for (const other of session.shown.items.filter((i) => i.edit.original.toLowerCase() === word.toLowerCase())) session.decide(other, null);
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
    const { original, kind, explanation } = item.edit;
    const doubt = kindOf(item) === "doubt";
    here = index;
    opened = item;
    app.stopReading();
    app.minou.set({ asking: doubt });
    card.dataset.question = doubt;
    $("card-title").textContent = title(item);
    $("why").textContent = explanation || WHY[kind] || "";
    $("options").replaceChildren(...options(item).map(({ choice, label, pressed }) => make("button", {
      type: "button", className: choice === null ? "btn own" : "btn word", textContent: label, aria: { pressed },
      onclick: () => decide(item, choice),
    })));
    $("save").hidden = !learnable(original);
    $("save").querySelector("span").textContent = SAY.always(original);
    $("save").onclick = () => learn(item);
    element.focus({ preventScroll: true });                 // where the dialog gives the focus back
    card.showModal();
    card.scrollTop = 0;
    place(element);
    card.querySelector("#options [aria-pressed=true], #options button").focus({ preventScroll: true });
  }

  /** Under the text if there is room, so that the sentence can still be read; if not under the word, or over it. */
  function place(element) {
    const word = element.getBoundingClientRect();
    const { width, height } = card.getBoundingClientRect();
    const lines = document.createRange();
    lines.selectNodeContents(result);
    const fits = (top) => top + height < innerHeight - 16;
    const [end, below, above] = [lines.getBoundingClientRect().bottom + 12, word.bottom + 12, word.top - height - 12];
    const top = fits(end) ? end : fits(below) ? below : above >= 12 ? above : (innerHeight - height) / 2;
    card.style.left = `${Math.max(12, Math.min(word.left - 12, document.documentElement.clientWidth - width - 18))}px`;
    card.style.top = `${Math.max(10, top)}px`;
  }

  function closeCard() {
    if (!opened) return;
    opened = null;
    card.close();
    app.minou.set({ asking: false });
    if (late) draw();
    focusMark(here);
  }
  $("dismiss").addEventListener("click", closeCard);
  // Escape, or a click outside. The event comes a moment later, and the card may be open again on another word.
  card.addEventListener("close", () => { if (!card.open) closeCard(); });
  addEventListener("resize", () => opened && marks[here] && place(marks[here].element));

  result.addEventListener("click", ({ target }) => {
    const index = marks.findIndex(({ element }) => element.contains(target));
    if (index >= 0 && getSelection().isCollapsed) openCard(index);
  });
  // Only the text: with its look, Word would also paste the background, the size and the underlines.
  result.addEventListener("copy", (event) => {
    const selection = getSelection();
    if (selection.isCollapsed) return;
    const piece = selection.getRangeAt(0).cloneContents();
    for (const old of piece.querySelectorAll("del")) old.remove();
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
  });

  function mark(item, original, word) {
    const element = make("span", { className: `mark ${kindOf(item)}`, tabIndex: -1, aria: { role: "button", haspopup: "dialog", description: describe(item) } });
    element.append(word || make("del", { textContent: original }));       // a word that goes away is still there to click
    return element;
  }

  function draw() {
    late = false;
    const { shown, phase } = session;
    const busy = phase === "correcting";
    result.setAttribute("aria-busy", busy);
    result.classList.toggle("empty", !shown);
    marks = [];
    if (!shown) {
      result.textContent = busy ? SAY.busy : SAY.empty;
      legend.textContent = busy ? SAY.soon : SAY.later;
      result.tabIndex = -1;
      result.removeAttribute("aria-description");
      return;
    }
    const focused = result.contains(document.activeElement);
    const { scrollTop } = result;
    const pieces = session.segments();
    const around = pieces.map((piece, i) => (piece.type === "text" ? touching(piece.text, i > 0, i < pieces.length - 1) : null));
    result.replaceChildren(...pieces.map((piece, i) => {
      if (piece.type === "text") return around[i][1];
      const element = mark(piece.item, piece.original, piece.current);
      marks.push({ item: piece.item, element });
      return make("span", { className: "together" }, around[i - 1]?.[2] ?? "", element, around[i + 1]?.[0] ?? "");
    }));
    result.scrollTop = scrollTop;
    here = Math.max(0, Math.min(here, marks.length - 1));
    if (marks.length) marks[here].element.tabIndex = 0;
    result.tabIndex = marks.length ? -1 : 0;                // without words to stop at, the keyboard still has to scroll it
    result.setAttribute("aria-description", marks.length ? SAY.keys : "");
    if (focused) focusMark(here);
    const kinds = new Set(marks.map(({ item }) => kindOf(item)));
    const names = Object.entries(SAY.legend).filter(([kind]) => kinds.has(kind));
    legend.replaceChildren(...names.map(([kind, label]) => make("span", { className: `key ${kind}`, textContent: label })),
      marks.length ? make("span", { className: "with-keys", textContent: SAY.hintKeys }) : SAY.nothing);
  }

  session.subscribe((what) => {
    if (what === "text" && (session.shown || result.getAttribute("aria-busy") !== "true")) return;     // nothing to draw on each letter
    if (opened && what === "result") late = true;           // never move a button under the pointer
    else draw();
  });
  draw();
}
