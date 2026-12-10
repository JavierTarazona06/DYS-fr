// Joins the page, the session and the bridge. Changes, comfort and speech hang from `app`.
import { mount as mountAi } from "./ai.js";
import { connect } from "./bridge.js";
import { mount as mountChanges } from "./changes.js";
import { mount as mountComfort } from "./comfort.js";
import { createSession } from "./session.js";
import { createSettings } from "./settings.js";
import { mount as mountSpeech } from "./speech.js";

const SAY = {
  starting: "Le correcteur se prépare. Vous pouvez déjà écrire.",
  ready: "Le correcteur est prêt.",
  broken: "Le correcteur ne démarre pas. Fermez DYS-fr, puis ouvrez-le de nouveau.",
  empty: "Écrivez ou collez d’abord un texte.",
  correcting: "Correction en cours…",
  waiting: "Le correcteur finit de se préparer. La correction arrive juste après.",
  interrupted: "Votre texte a changé. Appuyez de nouveau sur « Corriger ».",
  stale: "Votre texte a changé depuis cette correction. Appuyez sur « Corriger » pour la mettre à jour.",
  clean: "Aucune erreur trouvée.",
  reading: "L’IA relit votre texte…",
  read: "L’IA a fini de relire.",
  unread: "L’IA n’a pas pu tout relire. Votre correction reste là.",
  partial: "Une partie du texte n’a pas pu être vérifiée.",
  copied: "Texte corrigé copié.",
  copiedStale: "Texte copié, mais sans vos derniers changements : appuyez d’abord sur « Corriger ».",
  copyFailed: "La copie n’a pas marché. Sélectionnez le texte corrigé, puis appuyez sur Ctrl + C.",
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
  const elements = {
    editor: $("editor"), correct: $("correct"), result: $("result"), copy: $("copy"), status: $("status"),
    toolbar: $("toolbar"), resultActions: $("result-actions"), changes: $("changes"),
  };
  const { editor, result, status } = elements;
  const session = createSession();
  const ready = connect();
  let engine = "starting";
  let lastError = "";
  let advanced = "off";

  const app = {
    session, elements, ready,
    settings: createSettings(ready, 400, { theme: root.documentElement.dataset.theme }),
    say(message) { status.textContent = message; },
    /** changes.js replaces it to draw the corrections one by one. */
    drawResult() { result.textContent = session.resultText(); },
    correct,
  };

  async function correct() {
    session.setText(editor.value);
    const request = session.begin();
    if (!request) {
      app.say(SAY.empty);
      editor.focus();
      return;
    }
    app.say(engine === "starting" ? SAY.waiting : SAY.correcting);
    try {
      const { accepted } = await (await ready).correct({ ...request, level: app.settings.value.level });
      if (!accepted) app.say(SAY.broken);
    } catch {
      app.say(SAY.broken);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(session.resultText());
      app.say(session.stale ? SAY.copiedStale : SAY.copied);
    } catch {
      app.say(SAY.copyFailed);
    }
  }

  function onText() {
    const interrupted = session.phase === "correcting";
    const wasStale = session.stale;
    const abandoned = session.setText(editor.value);
    if (abandoned) ready.then((bridge) => bridge.cancel(abandoned)).catch(() => {});
    if (interrupted) app.say(SAY.interrupted);
    else if (session.stale && !wasStale) app.say(SAY.stale);
  }

  /** @param {import("./contracts.js").BridgeEvent} event */
  function onEvent(event) {
    if (event.type === "status") {
      const before = engine;
      const wasReading = advanced === "working";
      ({ engine, advanced } = event);
      if (engine === "failed") app.say(SAY.broken);
      else if (before !== engine && session.phase === "idle" && !session.shown) app.say(SAY[engine]);
      else if (session.phase === "done" && !session.stale && wasReading !== (advanced === "working")) {
        const outcome = summary(session.counts(), session.shown.status);
        const end = { ready: SAY.read, failed: SAY.unread }[advanced] ?? "";      // "" when it was turned off meanwhile
        app.say(wasReading ? `${end} ${outcome}`.trim() : `${outcome} ${SAY.reading}`);
      }
    } else if (event.type === "error") {
      lastError = event.message;
      if (event.request_id === undefined) app.say(event.message);
    } else if (event.type === "result" && session.receive(event.result)) {
      if (session.phase === "failed") app.say(lastError || SAY.broken);
      // What the AI adds is told once, when it ends: a screen reader says every change of the status.
      else if (event.result.stage === "base") app.say(summary(session.counts(), session.shown.status));
    }
  }

  session.subscribe(() => {
    if (!session.shown) return;
    result.classList.remove("empty");
    elements.copy.disabled = false;
    app.drawResult();
  });
  editor.addEventListener("input", onText);
  elements.correct.addEventListener("click", correct);
  elements.copy.addEventListener("click", copy);
  root.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.ctrlKey && !event.isComposing) {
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

  for (const mount of [mountChanges, mountComfort, mountAi, mountSpeech]) mount(app);
  app.say(SAY.starting);
  ready.then(async (bridge) => {
    bridge.onEvent(onEvent);
    onEvent({ type: "status", ...(await bridge.status()) });
    root.documentElement.dataset.ready = "true";
  }).catch(() => app.say(SAY.broken));
  return app;
}

if (typeof document !== "undefined") start();
