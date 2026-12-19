// What the window knows: the text, the correction on screen and what the person decided. No DOM here.
import { render } from "./contracts.js";

/** @typedef {import("./contracts.js").Edit} Edit */
/** @typedef {import("./contracts.js").Result} Result */
/** @typedef {{start: number, end: number}} Span */
/**
 * One correction on screen.
 * @typedef {Object} Item
 * @property {Edit} edit
 * @property {"applied"|"doubtful"} group
 * @property {string|null|undefined} choice  undefined: nobody touched it; null: keep the person's word; string: use this one
 * @property {Span|null} at                  where the word is now in the editor; null once the person rewrites it
 */
/** @typedef {{text: string, revision: number, status: Result["status"], items: Item[]}} Shown */
/** @typedef {"idle"|"correcting"|"done"|"failed"} Phase */

const LETTER = /[\p{L}\p{N}]/u;
const order = (a, b) => a.edit.start - b.edit.start || a.edit.end - b.edit.end;
const decided = (item) => item.choice !== undefined;

/** @param {Span} a @param {Span} b */
export function overlaps(a, b) {
  return (a.start < b.end && b.start < a.end) || (a.start === b.start && a.end === b.end);
}

/** The one stretch that differs: `before.slice(from, to)` was replaced; what follows moved by `shift`. */
export function findChange(before, after) {
  const most = Math.min(before.length, after.length);
  let from = 0;
  while (from < most && before[from] === after[from]) from += 1;
  let tail = 0;
  while (tail < most - from && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail += 1;
  return { from, to: before.length - tail, shift: after.length - before.length };
}

/** Where a word went after a change, or null if the change altered it (typing right next to it counts). */
export function follow(span, change, text) {
  if (!span) return null;
  const move = span.end <= change.from ? 0 : span.start >= change.to ? change.shift : null;
  if (move === null) return null;
  const start = span.start + move;
  const end = span.end + move;
  const glued = (i) => i > 0 && i < text.length && LETTER.test(text[i - 1]) && LETTER.test(text[i]);
  return start < end && (glued(start) || glued(end)) ? null : { start, end };
}

/** The edit that this item puts in the text, or null if the text keeps the person's word. */
function active({ edit, group, choice }) {
  if (choice === null || (choice === undefined && group === "doubtful")) return null;
  return choice === undefined ? edit : { start: edit.start, end: edit.end, replacement: choice };
}

function moveEdit(edit, { start, end }) {
  return { ...edit, id: `${start}:${end}:${edit.replacement}`, start, end };
}

/** New items, minus the ones that touch something already settled. */
function addTo(kept, result) {
  const fresh = ["applied", "doubtful"].flatMap((group) => result[group].map((edit) => (
    { edit, group, choice: undefined, at: { start: edit.start, end: edit.end } })));
  return [...kept, ...fresh.filter((item) => !kept.some((k) => overlaps(k.edit, item.edit)))].sort(order);
}

export function createSession() {
  let text = "";
  let revision = 0;
  let requests = 0;
  /** @type {string|null} */
  let request = null;
  /** @type {Phase} */
  let phase = "idle";
  /** @type {Shown|null} */
  let shown = null;
  const listeners = new Set();
  const changed = (what) => listeners.forEach((callback) => callback(what));

  return {
    get text() { return text; },
    get revision() { return revision; },
    get phase() { return phase; },
    get shown() { return shown; },
    /** The person kept writing after the correction on screen. */
    get stale() { return shown !== null && shown.revision !== revision; },

    /** @param {(what: "text"|"request"|"result"|"decision") => void} callback */
    subscribe(callback) {
      listeners.add(callback);
      return () => listeners.delete(callback);
    },

    /**
     * The editor changed. The correction on screen stays, but late answers to the old text are dropped.
     * @returns {string|null} the request that nobody waits for any more
     */
    setText(next) {
      if (next === text) return null;
      const change = findChange(text, next);
      text = next;
      revision += 1;
      for (const item of shown?.items ?? []) item.at = follow(item.at, change, next);
      const abandoned = request;
      request = null;
      if (phase === "correcting") phase = "idle";
      changed("text");
      return abandoned;
    },

    /** The person starts another text: the correction and the decisions of the previous one go away. */
    clear() {
      request = shown = null;
      phase = "idle";
      changed("result");
    },

    /** @returns {{request_id: string, revision: number, text: string}|null} null without anything to correct */
    begin() {
      if (!text.trim()) return null;
      requests += 1;
      request = `r${requests}`;
      phase = "correcting";
      changed("request");
      return { request_id: request, revision, text };
    },

    /**
     * @param {Result} result
     * @returns {boolean} false if it is late and was ignored
     */
    receive(result) {
      if (result.revision !== revision || result.request_id !== request) return false;
      if (result.stage === "base") {
        phase = result.status === "failed" ? "failed" : "done";
        if (phase === "done") {
          const settled = (shown?.items ?? []).filter((item) => decided(item) && item.at)
            .map((item) => ({ ...item, edit: moveEdit(item.edit, item.at), at: { ...item.at } }));
          shown = { text: result.original, revision, status: result.status, items: addTo(settled, result) };
        }
      } else {
        if (phase !== "done" || !shown || shown.revision !== revision) return false;
        const [low, high] = result.replaced_span;
        const kept = shown.items.filter((item) => decided(item) || item.edit.start < low || item.edit.end > high);
        shown = { ...shown, items: addTo(kept, result) };
      }
      changed("result");
      return true;
    },

    /**
     * What the person wants for one word. From then on no new correction touches it.
     * @param {Item} item
     * @param {string|null} choice  null keeps their word
     */
    decide(item, choice) {
      item.choice = choice === item.edit.original ? null : choice;
      changed("decision");
    },

    resultText() {
      return shown ? render(shown.text, shown.items.map(active).filter(Boolean)) : "";
    },

    /**
     * The corrected text in pieces, in order, to draw it.
     * @returns {({type: "text", text: string} | {type: "change", item: Item, original: string, current: string})[]}
     */
    segments() {
      const out = [];
      let at = 0;
      const plain = (end) => { if (end > at) out.push({ type: "text", text: shown.text.slice(at, end) }); };
      for (const item of shown?.items ?? []) {
        const { start, end, original } = item.edit;
        plain(start);
        out.push({ type: "change", item, original, current: active(item)?.replacement ?? original });
        at = end;
      }
      if (shown) plain(shown.text.length);
      return out;
    },

    /** `corrected`: words that differ from the person's; `open`: doubts without an answer. */
    counts() {
      const items = shown?.items ?? [];
      return {
        corrected: items.filter(active).length,
        open: items.filter((item) => item.group === "doubtful" && !decided(item)).length,
      };
    },
  };
}
