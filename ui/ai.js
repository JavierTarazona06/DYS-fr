// The optional AI in the settings panel: get the model, then turn it on or off.
// Nothing shows if this installation cannot run it.

/** @typedef {import("./contracts.js").ModelInfo} ModelInfo */

const SAY = {
  starting: "L’IA se prépare.",
  failed: "L’IA n’a pas pu démarrer. Fermez d’autres programmes pour libérer de la mémoire, puis corrigez de nouveau.",
  memory: "Il n’y a pas assez de mémoire libre en ce moment. Fermez d’autres programmes avant d’utiliser l’IA.",
  got: "L’IA est prête. Elle relira votre prochaine correction.",
  stopped: "Téléchargement arrêté. Il reprendra au même endroit.",
  lost: "Le téléchargement n’a pas marché. Vérifiez la connexion et la place sur le disque, puis réessayez.",
  checking: "Vérification du fichier…",
};
const size = (bytes) => `${(bytes / 1e9).toFixed(1).replace(".", ",")} Go`;

/**
 * What to show. No DOM, so that it can be tested.
 * @param {ModelInfo|undefined} model
 * @param {{enabled: boolean, advanced: string, received?: number, verifying?: boolean}} now
 */
export function view(model, { enabled, advanced, received = 0, verifying = false }) {
  if (!model) return { hidden: true };
  const downloading = model.state === "downloading";
  const ready = model.state === "ready";
  let note = "";
  if (downloading) note = verifying ? SAY.checking : `Téléchargement : ${Math.floor(100 * received / model.size_bytes)} %`;
  else if (ready && enabled && advanced === "starting") note = SAY.starting;
  else if (ready && enabled && advanced === "failed") note = SAY.failed;
  else if (!model.ram_ok && !(enabled && ["ready", "working"].includes(advanced))) note = SAY.memory;
  return { hidden: false, get: model.state === "absent", downloading, ready, note, button: `Télécharger l’IA (${size(model.size_bytes)})` };
}

const PANEL = `
  <h3 id="ai-title">Relecture par l’IA</h3>
  <p class="hint">Facultatif. Une IA relit votre texte phrase par phrase et trouve plus d’erreurs. Elle travaille sur votre ordinateur : votre texte n’est envoyé nulle part.</p>
  <div id="ai-get"><button type="button"></button>
    <p class="hint">L’IA s’appelle Gemma 3 et vient de Google. En la téléchargeant, vous acceptez ses conditions : ai.google.dev/gemma/terms</p></div>
  <div id="ai-wait"><progress aria-labelledby="ai-title"></progress> <button type="button">Arrêter</button></div>
  <div id="ai-on" class="pick wide"><label><input type="checkbox"><span>Relire avec l’IA<small>La première correction arrive aussi vite. L’IA la complète ensuite.</small></span></label></div>
  <p id="ai-note" role="status"></p>`;

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const panel = document.getElementById("comfort");
  const section = Object.assign(document.createElement("section"), { id: "ai", hidden: true, innerHTML: PANEL });
  section.setAttribute("aria-labelledby", "ai-title");
  panel.querySelector("#words-title").closest("section").before(section);
  const $ = (selector) => section.querySelector(selector);
  const get = $("#ai-get button");
  const stop = $("#ai-wait button");
  const box = $("#ai-on input");
  /** @type {ModelInfo|undefined} */
  let model;
  const now = { enabled: false, advanced: "off", received: 0, verifying: false };

  function show() {
    const seen = view(model, now);
    section.hidden = seen.hidden;
    if (seen.hidden) return;
    const focused = section.contains(document.activeElement);
    $("#ai-get").hidden = !seen.get;
    $("#ai-wait").hidden = !seen.downloading;
    $("#ai-on").hidden = !seen.ready;
    get.textContent = seen.button;
    Object.assign($("progress"), { max: model.size_bytes, value: now.received });
    box.checked = now.enabled;
    if ($("#ai-note").textContent !== seen.note) $("#ai-note").textContent = seen.note;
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
    Object.assign(now, { received: 0, verifying: false });
    const { accepted } = await (await app.ready).models_download(model.id);
    if (!accepted) app.say(SAY.lost);
    await refresh();
  });
  stop.addEventListener("click", async () => (await app.ready).models_cancel());
  box.addEventListener("input", (event) => event.stopPropagation());       // comfort.js saves its own inputs by name
  box.addEventListener("change", () => app.settings.update({ advanced_enabled: box.checked }));
  app.settings.subscribe((settings) => {
    now.enabled = settings.advanced_enabled;
    show();
  });
  panel.addEventListener("beforetoggle", ({ newState }) => { if (newState === "open") refresh(); });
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
        // Whoever downloads it wants it: it is on from now, and the box is there to turn it off.
        if (event.state === "done") app.settings.update({ advanced_enabled: true });
        app.say({ done: SAY.got, cancelled: SAY.stopped }[event.state] ?? SAY.lost);
        refresh();
      }
    });
    now.advanced = (await bridge.status()).advanced;
    await refresh();
  }).catch(() => {});
}
