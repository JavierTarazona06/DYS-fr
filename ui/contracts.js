// Mirror of src/dysfr/contracts.py for the window. Positions here are UTF-16 units:
// Python has already converted them (result_to_wire), so text.slice(start, end) just works.

/**
 * @typedef {Object} Edit
 * @property {string} id            `${start}:${end}:${replacement}`
 * @property {number} start         position in the original text
 * @property {number} end
 * @property {string} original      always text.slice(start, end)
 * @property {string} replacement
 * @property {"ortografia"|"homofono"|"concordancia"|"acento"|"puntuacion"|"segmentacion"} kind
 * @property {string} source        "lt:<RULE_ID>" | "llm:<model>"
 * @property {number} confidence    0..1
 * @property {string[]} alternatives
 * @property {string} reason        key of the explanation
 * @property {string} explanation   one French sentence, or "" when there is none
 */

/**
 * @typedef {Object} Result
 * @property {string} request_id
 * @property {number} revision      drop the result if the editor is already past it
 * @property {"base"|"advanced"} stage
 * @property {"corrected"|"nothing_found"|"partial"|"failed"} status
 * @property {string} original      the whole text, also in "advanced"
 * @property {Edit[]} applied       sorted; active by default
 * @property {Edit[]} doubtful      sorted; never overlap `applied`; do not change the text until chosen
 * @property {number} refused_count
 * @property {[number, number]|null} replaced_span  null in "base"; in "advanced", the sentence whose edits are replaced
 * @property {Record<string, number>} timings_ms
 */

/**
 * @typedef {Object} Status
 * @property {"starting"|"ready"|"failed"} engine
 * @property {"off"|"unavailable"|"starting"|"ready"|"working"|"failed"} advanced   working: it is reading the text
 */

/**
 * @typedef {{type: "status"} & Status} StatusEvent
 * @typedef {{type: "result", result: Result}} ResultEvent
 * @typedef {{type: "download_progress", model_id: string, received: number, total: number,
 *   state: "downloading"|"verifying"|"done"|"cancelled"|"failed"}} DownloadEvent
 * @typedef {{type: "error", code: string, message: string, request_id?: string, revision?: number}} ErrorEvent
 *   `message` is French and can be shown. A failed correction sends the error first and then a
 *   result with status "failed", so every correct() ends in exactly one "base" result unless cancelled.
 * @typedef {StatusEvent|ResultEvent|DownloadEvent|ErrorEvent} BridgeEvent
 */

/**
 * @typedef {Object} CorrectRequest
 * @property {string} request_id
 * @property {number} revision
 * @property {string} text
 * @property {"fidele"|"equilibre"} level
 */

/**
 * @typedef {Object} ModelInfo
 * @property {string} id
 * @property {string} label
 * @property {number} size_bytes
 * @property {"absent"|"downloading"|"ready"} state
 * @property {boolean} ram_ok       false: not enough free memory, do not offer it
 */

/**
 * What ui/bridge.js gives to the rest of the window. Every call is asynchronous.
 * @typedef {Object} Bridge
 * @property {() => Promise<Status>} status
 * @property {(request: CorrectRequest) => Promise<{accepted: boolean}>} correct  results arrive as events
 * @property {(request_id: string) => Promise<void>} cancel
 * @property {() => Promise<Settings>} settings_get
 * @property {(patch: Partial<Settings>) => Promise<Settings>} settings_set       returns all the settings
 * @property {() => Promise<string[]>} dictionary_list
 * @property {(word: string) => Promise<string[]>} dictionary_add                 returns the whole list
 * @property {(word: string) => Promise<string[]>} dictionary_remove
 * @property {() => Promise<ModelInfo[]>} models_status
 * @property {(model_id: string) => Promise<{accepted: boolean}>} models_download
 * @property {() => Promise<void>} models_cancel
 * @property {(callback: (event: BridgeEvent) => void) => (() => void)} onEvent   returns the unsubscribe function
 */

/** @typedef {typeof DEFAULT_SETTINGS} Settings */

export const DEFAULT_SETTINGS = Object.freeze({
  level: "equilibre",        // fidele | equilibre
  advanced_enabled: false,
  model_id: "",
  font: "lexend",            // lexend | atkinson | opendyslexic | system
  theme: "creme",            // creme | clair | sombre | contraste
  font_size: 20,             // px
  line_height: 1.8,
  letter_spacing: 0.03,      // em
  word_spacing: 0.12,        // em
  calm: false,               // Minou does not move
  pet_glasses: "round",      // none | round | square
  pet_hat: "none",           // none | beret | magic
  pet_coat: "violet",        // violet | blue | green | ginger
});

/** Every method of the bridge except onEvent: they are also the names on the Python side. */
export const BRIDGE_CALLS = Object.freeze([
  "status", "correct", "cancel", "settings_get", "settings_set",
  "dictionary_list", "dictionary_add", "dictionary_remove",
  "models_status", "models_download", "models_cancel",
]);

/**
 * The shown text always comes from here, never from a string sent by Python.
 * @param {string} text
 * @param {Pick<Edit, "start"|"end"|"replacement">[]} edits  must not overlap
 */
export function render(text, edits) {
  let out = "";
  let at = 0;
  for (const edit of [...edits].sort((a, b) => a.start - b.start || a.end - b.end)) {
    out += text.slice(at, edit.start) + edit.replacement;
    at = edit.end;
  }
  return out + text.slice(at);
}

/**
 * Throws if a wire result breaks the contract. For tests and the fake bridge.
 * @param {Result} result
 */
export function checkResult(result) {
  const { original: text, applied, doubtful, replaced_span: span } = result;
  const fail = (why) => { throw new Error(`${result.request_id}/${result.stage}: ${why}`); };
  if (!["base", "advanced"].includes(result.stage)) fail("unknown stage");
  if (!["corrected", "nothing_found", "partial", "failed"].includes(result.status)) fail("unknown status");
  if ((span === null) !== (result.stage === "base")) fail("replaced_span is only for the advanced stage");
  const [low, high] = span ?? [0, text.length];
  const shown = [...applied, ...doubtful].sort((a, b) => a.start - b.start || a.end - b.end);
  if (["failed", "nothing_found"].includes(result.status) && shown.length) fail("unexpected edits");
  if (result.status === "corrected" && !shown.length) fail("corrected without edits");
  shown.forEach((edit, i) => {
    if (edit.start < low || edit.end > high || edit.start > edit.end) fail(`${edit.id} out of range`);
    if (text.slice(edit.start, edit.end) !== edit.original) fail(`${edit.id} does not match the text`);
    if (edit.id !== `${edit.start}:${edit.end}:${edit.replacement}`) fail(`${edit.id} is a wrong id`);
    const next = shown[i + 1];
    if (next && (next.start < edit.end || (next.start === edit.start && next.end === edit.end))) {
      fail(`${edit.id} and ${next.id} overlap`);
    }
  });
}
