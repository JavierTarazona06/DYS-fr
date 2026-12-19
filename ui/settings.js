// The settings on this side: they act at once and are saved a moment later, so a slider never waits for Python.
import { DEFAULT_SETTINGS } from "./contracts.js";

/** @typedef {import("./contracts.js").Settings} Settings */

/**
 * @param {Promise<import("./contracts.js").Bridge>} ready
 * @param {number} [delayMs] quiet time before saving
 * @param {Partial<Settings>} [first] what the page already wears, until the rest arrives
 */
export function createSettings(ready, delayMs = 400, first = {}) {
  let value = { ...DEFAULT_SETTINGS, ...first };
  let unsaved = {};
  let timer;
  const listeners = new Set();
  const changed = () => listeners.forEach((callback) => callback(value));

  async function save() {
    const patch = unsaved;
    unsaved = {};
    try {
      await (await ready).settings_set(patch);
    } catch {
      unsaved = { ...patch, ...unsaved };    // goes again with the next change
    }
  }

  const loaded = ready.then((bridge) => bridge.settings_get()).then((saved) => {
    value = { ...value, ...saved, ...unsaved };    // what the person already changed wins
    changed();
  }).catch(() => {});

  return {
    loaded,
    get value() { return value; },
    /** @param {(settings: Settings) => void} callback called now and after each change */
    subscribe(callback) {
      listeners.add(callback);
      callback(value);
      return () => listeners.delete(callback);
    },
    /** @param {Partial<Settings>} patch  @param {number} [wait]  0 for what is chosen once and for all */
    update(patch, wait = delayMs) {
      value = { ...value, ...patch };
      unsaved = { ...unsaved, ...patch };
      changed();
      clearTimeout(timer);
      timer = setTimeout(save, wait);
    },
  };
}
