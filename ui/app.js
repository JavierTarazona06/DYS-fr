// Joins the page, the session and the bridge. Everything else hangs from `app`.
import { mount as mountAi } from "./ai.js";
import { connect } from "./bridge.js";
import { mount as mountChanges } from "./changes.js";
import { mount as mountComfort } from "./comfort.js";
import { decorate, icon } from "./drawing.js";
import { mount as mountMascot } from "./mascot.js";
import { createSession } from "./session.js";
import { createSettings } from "./settings.js";
import { mount as mountSpeech } from "./speech.js";
import { mount as mountWardrobe } from "./wardrobe.js";
import { mount as mountWriting } from "./writing.js";

const SAY = {
  starting: "Le correcteur se prépare. Tu peux déjà écrire.",
  ready: "Le correcteur est prêt.",
  broken: "Le correcteur ne démarre pas. Ferme DYS-fr, puis ouvre-le de nouveau.",
  empty: "Écris ou colle d’abord un texte.",
  correcting: "Correction en cours…",
  waiting: "Le correcteur finit de se préparer. La correction arrive juste après.",
  interrupted: "Ton texte a changé. Appuie de nouveau sur « Corriger ».",
  stale: "Ton texte a changé depuis cette correction. Appuie sur « Corriger » pour la mettre à jour.",
  clean: "Aucune erreur trouvée.",
  reading: "L’IA relit ton texte…",
  read: "L’IA a fini de relire.",
  unread: "L’IA n’a pas pu tout relire. Ta correction reste là.",
  partial: "Une partie du texte n’a pas pu être vérifiée.",
  copied: "Ton texte est copié.",
  copiedStale: "Texte copié, mais sans tes derniers changements : appuie d’abord sur « Corriger ».",
  copyFailed: "La copie n’a pas marché. Sélectionne le texte corrigé, puis appuie sur Ctrl + C.",
};

/** @param {{corrected: number, open: number}} counts */
export function summary({ corrected, open }, status) {
  const parts = [];
  if (corrected) parts.push(corrected === 1 ? "1 correction faite." : `${corrected} corrections faites.`);
  if (open) parts.push(open === 1 ? "1 mot à vérifier." : `${open} mots à vérifier.`);
  if (status === "partial") parts.push(SAY.partial);
  return parts.join(" ") || SAY.clean;
}

export function start(root = document) {
  const $ = (id) => root.getElementById(id);
  const elements = Object.fromEntries(["editor", "correct", "result", "legend", "copy", "listen", "review", "status"].map((id) => [id, $(id)]));
  const { editor, result, review, status } = elements;
  const session = createSession();
  const ready = connect();
  let engine = "starting";
  let lastError = "";
  let advanced = "off";
  let outcome = "";           // the last count that was told

  const app = {
    session, elements, ready,
    settings: createSettings(ready, 400, window.savedSettings),
    /** `visible` false: only for a screen reader, because the page already shows it. */
    say(message, visible = true) {
      status.classList.toggle("sr", !visible);
      status.textContent = message;
    },
    /** A button in the place of the messages, until the next one. */
    offer(label, action) {
      const button = Object.assign(root.createElement("button"), { type: "button", className: "text-btn", textContent: label, onclick: action });
      app.say("");
      status.append(button);
    },
    write(text) {
      editor.value = text;
      onText();
    },
    /** An empty page: neither the text nor its corrections stay. */
    startAgain() {
      app.write("");
      session.clear();
      app.say("");
    },
    correct,
    minou: { set() {} },      // mascot.js
    stopReading() {},         // speech.js
  };

  async function correct() {
    session.setText(editor.value);
    app.stopReading();
    review.textContent = "";
    const request = session.begin();
    if (!request) {
      app.say(SAY.empty);
      editor.focus();
      return;
    }
    if (engine === "starting") app.say(SAY.waiting);
    else app.say(SAY.correcting, false);
    try {
      const { accepted } = await (await ready).correct({ ...request, level: app.settings.value.level });
      if (!accepted) app.say(SAY.broken);
    } catch {
      app.say(SAY.broken);
    }
  }

  const copyLabel = (symbol, label) => { elements.copy.innerHTML = icon(symbol) + label; };
  async function copy() {
    try {
      await navigator.clipboard.writeText(session.resultText());
      copyLabel("check", "Copié !");
      if (session.stale) app.say(SAY.copiedStale);
      else app.say(SAY.copied, false);
    } catch {
      app.say(SAY.copyFailed);
    }
  }

  function onText() {
    const interrupted = session.phase === "correcting";
    const wasStale = session.stale;
    const abandoned = session.setText(editor.value);
    if (abandoned) ready.then((bridge) => bridge.cancel(abandoned)).catch(() => {});
    if (session.stale || interrupted) review.textContent = "";
    if (interrupted) app.say(SAY.interrupted);
    else if (session.stale && !wasStale) app.say(SAY.stale);
  }

  function tell() {
    const next = summary(session.counts(), session.shown.status);
    if (next !== outcome) app.say(next);
    outcome = next;
  }

  /** In one column the result is under the fold: whoever asked for it is taken there. */
  function reveal() {
    if (root.querySelector("dialog[open]") || result.getBoundingClientRect().top < innerHeight * .64) return;
    result.focus({ preventScroll: true });
    result.scrollIntoView({ block: "start" });
  }

  /** @param {import("./contracts.js").BridgeEvent} event */
  function onEvent(event) {
    if (event.type === "status") {
      const before = engine;
      const wasReading = advanced === "working";
      ({ engine, advanced } = event);
      app.minou.set({ engine });
      if (engine === "failed") app.say(SAY.broken);
      else if (before !== engine && session.phase === "idle" && !session.shown) app.say(SAY[engine], engine !== "ready");
      else if (session.phase === "done" && !session.stale && wasReading !== (advanced === "working")) {
        review.textContent = wasReading ? { ready: SAY.read, failed: SAY.unread }[advanced] ?? "" : SAY.reading;    // "" when it was turned off meanwhile
        if (wasReading) tell();       // what the AI adds is told once, when it ends: a screen reader says every change
      }
    } else if (event.type === "error") {
      lastError = event.message;
      if (event.request_id === undefined) app.say(event.message);
    } else if (event.type === "result" && session.receive(event.result)) {
      if (session.phase === "failed") app.say(lastError || SAY.broken);
      else if (event.result.stage === "base") {
        outcome = "";
        tell();
        reveal();
      }
    }
  }

  session.subscribe(() => {
    elements.copy.disabled = !session.shown;
    copyLabel("copy", "Copier");
  });
  editor.addEventListener("input", onText);
  elements.correct.addEventListener("click", correct);
  elements.copy.addEventListener("click", copy);
  root.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.ctrlKey && !event.isComposing && !root.querySelector("dialog[open]")) {
      event.preventDefault();
      correct();
    }
  });
  // Without this, dropping a file on the window opens it instead of the page and the text is lost.
  for (const type of ["dragover", "drop"]) {
    root.addEventListener(type, (event) => {
      if (event.target !== editor || event.dataTransfer?.types.includes("Files")) event.preventDefault();
    });
  }

  decorate(root);
  for (const mount of [mountMascot, mountWriting, mountChanges, mountComfort, mountWardrobe, mountAi, mountSpeech]) mount(app);
  app.say(SAY.starting);
  ready.then(async (bridge) => {
    bridge.onEvent(onEvent);
    onEvent({ type: "status", ...(await bridge.status()) });
    root.documentElement.dataset.ready = "true";
  }).catch(() => app.say(SAY.broken));
  return app;
}

if (typeof document !== "undefined") start();
