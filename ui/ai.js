// The optional AI in the settings panel: get the model, then turn it on or off.
// Nothing shows if this installation cannot run it.

/** @typedef {import("./contracts.js").ModelInfo} ModelInfo */

const SAY = {
  starting: "L’IA se prépare.",
  ready: "L’IA est prête pour ta prochaine correction.",
  off: "La relecture par l’IA est désactivée.",
  failed: "L’IA n’a pas pu démarrer. Ferme d’autres programmes pour libérer de la mémoire, puis corrige de nouveau.",
  memory: "Il n’y a pas assez de mémoire libre en ce moment. Ferme d’autres programmes avant d’utiliser l’IA.",
  going: "Téléchargement en cours.",
  paused: (done) => `Téléchargement en pause à ${done} %. Tu peux le reprendre ici.`,
  lost: "Le téléchargement n’a pas marché. Vérifie la connexion et la place sur le disque, puis réessaie.",
  checking: "Vérification du fichier…",
  again: "Reprendre le téléchargement",
};
const size = (bytes) => `${(bytes / 1e9).toFixed(1).replace(".", ",")} Go`;

/**
 * What to show. No DOM, so that it can be tested.
 * @param {ModelInfo|undefined} model
 * @param {{enabled: boolean, advanced: string, received?: number, verifying?: boolean, end?: "cancelled"|"failed"}} now
 *   `end`: how the last download finished, if it did not get to the end
 */
export function view(model, { enabled, advanced, received = 0, verifying = false, end }) {
  if (!model) return { hidden: true };
  const downloading = model.state === "downloading";
  const ready = model.state === "ready";
  const get = !downloading && !ready;
  const done = Math.floor(100 * received / model.size_bytes);
  const working = enabled && ["ready", "working"].includes(advanced);
  let note = "";
  if (downloading) note = verifying ? SAY.checking : SAY.going;
  else if (get && end) note = end === "failed" ? SAY.lost : SAY.paused(done);
  else if (ready && enabled && advanced === "starting") note = SAY.starting;
  else if (ready && enabled && advanced === "failed") note = SAY.failed;
  else if (!model.ram_ok && !working) note = SAY.memory;
  else if (ready) note = working ? SAY.ready : enabled ? "" : SAY.off;
  return {
    hidden: false, get, downloading, ready, note,
    progress: downloading ? (verifying ? SAY.checking : `Téléchargement : ${done} %`) : "",
    button: get && end && received ? SAY.again : `Télécharger l’IA (${size(model.size_bytes)})`,
  };
}

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const $ = (id) => document.getElementById(id);
  const section = $("ai");
  const [get, stop, box, note] = ["ai-download", "ai-stop", "ai-enabled", "ai-note"].map($);
  /** @type {ModelInfo|undefined} */
  let model;
  const now = { enabled: false, advanced: "off", received: 0, verifying: false, end: undefined };

  function show() {
    const seen = view(model, now);
    section.hidden = seen.hidden;
    if (seen.hidden) return;
    const focused = section.contains(document.activeElement);
    $("ai-get").hidden = !seen.get;
    $("ai-wait").hidden = !seen.downloading;
    $("ai-on").hidden = !seen.ready;
    get.querySelector("span").textContent = seen.button;
    Object.assign($("ai-progress"), { max: model.size_bytes, value: now.received });
    $("ai-percent").textContent = seen.progress;
    box.checked = now.enabled;
    note.classList.toggle("sr", seen.downloading);           // the bar already shows it
    if (note.textContent !== seen.note) note.textContent = seen.note;
    // The button that was pressed goes away: the keyboard goes to the one that takes its place.
    if (focused && document.activeElement?.closest("[hidden]")) (seen.get ? get : seen.downloading ? stop : box).focus();
  }

  async function refresh() {
    try {
      [model] = await (await app.ready).models_status();
    } catch {
      model = undefined;
    }
    show();
  }

  get.addEventListener("click", async () => {
    Object.assign(now, { verifying: false, end: undefined });
    const { accepted } = await (await app.ready).models_download(model.id);
    if (!accepted) now.end = "failed";
    await refresh();
  });
  stop.addEventListener("click", async () => (await app.ready).models_cancel());
  box.addEventListener("change", () => app.settings.update({ advanced_enabled: box.checked }, 0));
  app.settings.subscribe((settings) => {
    now.enabled = settings.advanced_enabled;
    show();
  });
  $("settings").addEventListener("click", refresh);
  app.ready.then(async (bridge) => {
    bridge.onEvent((event) => {
      if (event.type === "status") {
        now.advanced = event.advanced;
        show();
      } else if (event.type === "download_progress") {
        Object.assign(now, { received: event.received, verifying: event.state === "verifying" });
        if (event.state === "downloading" || event.state === "verifying") {
          show();
          return;
        }
        now.end = event.state === "done" ? undefined : event.state;
        // Whoever downloads it wants it: it is on from now, and the box is there to turn it off.
        if (event.state === "done") app.settings.update({ advanced_enabled: true }, 0);
        // With the panel closed nobody hears its note.
        if (!$("comfort").open) app.say(event.state === "done" ? SAY.ready : view({ ...model, state: "absent" }, now).note);
        refresh();
      }
    });
    now.advanced = (await bridge.status()).advanced;
    await refresh();
  }).catch(() => {});
}
