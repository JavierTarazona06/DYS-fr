// Stand-in for the Python side: open ui/index.html in a normal browser, or use it in `node --test`.
import { DEFAULT_SETTINGS } from "./contracts.js";

// Same table as src/dysfr/fakes.py.
const TABLE = {
  sui: ["suis", "ortografia", "apply", []],
  contant: ["content", "homofono", "apply", ["comptant"]],
  tro: ["trop", "ortografia", "apply", []],
  demin: ["demain", "ortografia", "apply", []],
  pome: ["pomme", "ortografia", "apply", []],
  bau: ["bal", "ortografia", "apply", ["beau"]],
  jamai: ["jamais", "ortografia", "apply", []],
  maire: ["mère", "homofono", "doubt", ["mère"]],
  poisson: ["poison", "homofono", "doubt", ["poison"]],
  champ: ["chant", "homofono", "doubt", ["chant"]],
};
const ADVANCED = { ...TABLE, bau: ["beau", "ortografia", "apply", []] };
const EXPLANATIONS = {
  ortografia: "Ce mot n’existe pas sous cette forme.",
  homofono: "Ces deux mots se prononcent pareil.",
};

function findEdits(text, table, source, [from, to] = [0, text.length]) {
  const found = { applied: [], doubtful: [] };
  for (const match of text.matchAll(/[\p{L}\p{N}_]+/gu)) {
    const start = match.index;
    const end = start + match[0].length;
    const hit = table[match[0].toLowerCase()];
    if (!hit || start < from || end > to) continue;
    const [word, kind, verdict, alternatives] = hit;
    const upper = match[0][0] !== match[0][0].toLowerCase();
    const replacement = upper ? word[0].toUpperCase() + word.slice(1) : word;
    found[verdict === "doubt" ? "doubtful" : "applied"].push({
      id: `${start}:${end}:${replacement}`, start, end, original: match[0], replacement, kind, source,
      confidence: verdict === "doubt" ? 0.5 : 0.95, alternatives: [...alternatives], reason: kind,
      explanation: EXPLANATIONS[kind] ?? "",
    });
  }
  return found;
}

/**
 * @param {{delayMs?: number, advancedDelayMs?: number, advanced?: boolean, fail?: boolean}} [options]
 *   `fail`: the engine is down, every correction ends in "failed". A text with «(panne)» takes only the AI down.
 * @returns {import("./contracts.js").Bridge}
 */
export function createFakeBridge({ delayMs = 120, advancedDelayMs = 900, advanced = true, fail = false } = {}) {
  const listeners = new Set();
  const cancelled = new Set();
  let settings = { ...DEFAULT_SETTINGS, ...globalThis.savedSettings };       // index.html?settings={…}
  let words = [];
  let download = null;
  const models = [{ id: "fake-1b", label: "Modèle de démonstration", size_bytes: 1_000_000, state: "absent", ram_ok: true }];

  const emit = (event) => listeners.forEach((callback) => callback(event));
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const state = (working = false) => ({ engine: fail ? "failed" : "ready", advanced: !advanced ? "off" : working ? "working" : "ready" });

  async function run({ request_id, revision, text }) {
    const result = (stage, status, edits, replaced_span = null) => emit({
      type: "result",
      result: { request_id, revision, stage, status, original: text, ...edits, refused_count: 0, replaced_span, timings_ms: {} },
    });
    await wait(delayMs);
    if (cancelled.has(request_id)) return;
    if (fail) {
      emit({ type: "error", code: "engine_unavailable", message: "Le correcteur ne répond pas. Ton texte n’a pas changé.", request_id, revision });
      result("base", "failed", { applied: [], doubtful: [] });
      return;
    }
    const base = findEdits(text, TABLE, "lt:FAKE");
    result("base", base.applied.length + base.doubtful.length ? "corrected" : "nothing_found", base);
    if (!advanced || !(base.applied.length + base.doubtful.length)) return;
    emit({ type: "status", ...state(true) });
    if (text.includes("(panne)")) {
      await wait(advancedDelayMs);
      emit({ type: "status", ...state(), advanced: "failed" });
      return;
    }
    for (const sentence of text.matchAll(/[^.!?\s][^.!?\r\n]*[.!?]*/g)) {
      const span = [sentence.index, sentence.index + sentence[0].length];
      const touched = [...base.applied, ...base.doubtful].some((e) => e.start >= span[0] && e.end <= span[1]);
      if (!touched) continue;
      await wait(advancedDelayMs);
      if (cancelled.has(request_id)) break;
      result("advanced", "corrected", findEdits(text, ADVANCED, "llm:FAKE", span), span);
    }
    emit({ type: "status", ...state() });
  }

  return {
    status: async () => state(),
    correct: async (request) => { void run(request); return { accepted: true }; },
    cancel: async (request_id) => { cancelled.add(request_id); },
    settings_get: async () => ({ ...settings }),
    settings_set: async (patch) => (settings = { ...settings, ...patch }),
    dictionary_list: async () => [...words],
    dictionary_add: async (word) => (words = [...new Set([...words, word])].sort((a, b) => a.localeCompare(b, "fr"))),
    dictionary_remove: async (word) => (words = words.filter((w) => w !== word)),
    models_status: async () => models.map((m) => ({ ...m })),
    models_download: async (model_id) => {
      const model = models.find((m) => m.id === model_id);
      if (!model || download) return { accepted: false };
      const job = (download = { cancelled: false, received: 0 });
      model.state = "downloading";
      void (async () => {
        const total = model.size_bytes;
        for (let i = 1; i <= 10 && !job.cancelled; i++) {
          await wait(delayMs);
          if (job.cancelled) break;
          job.received = (total * i) / 10;
          emit({ type: "download_progress", model_id, received: job.received, total, state: "downloading" });
        }
        model.state = job.cancelled ? "absent" : "ready";
        download = null;
        emit({ type: "download_progress", model_id, received: job.cancelled ? job.received : total, total, state: job.cancelled ? "cancelled" : "done" });
      })();
      return { accepted: true };
    },
    models_cancel: async () => { if (download) download.cancelled = true; },
    onEvent: (callback) => {
      listeners.add(callback);
      queueMicrotask(() => listeners.has(callback) && callback({ type: "status", ...state() }));
      return () => listeners.delete(callback);
    },
  };
}
