// The only door to Python. In a normal browser it opens onto the fake one.
import { BRIDGE_CALLS } from "./contracts.js";

/** @type {Set<(event: import("./contracts.js").BridgeEvent) => void>} */
const listeners = new Set();
/** Events that arrive while the page is still starting wait for the first listener. */
let early = [];

/** Python calls it with each event; positions already come in UTF-16. */
export function dispatch(event) {
  if (!listeners.size) early.push(event);
  for (const callback of [...listeners]) callback(event);
}

/** Resolves when pywebview has published its methods. */
function whenReady(host) {
  if (host.pywebview?.api?.status) return Promise.resolve();
  return new Promise((resolve) => host.addEventListener("pywebviewready", () => resolve(), { once: true }));
}

/**
 * @param {Window & typeof globalThis} [host]
 * @returns {Promise<import("./contracts.js").Bridge>}
 */
export async function connect(host = window) {
  // WebView2 defines chrome.webview before any script runs; pywebview arrives later.
  if (!host.pywebview && !host.chrome?.webview) {
    return (await import("./bridge.fake.js")).createFakeBridge();
  }
  host.__dysfr_dispatch = dispatch;
  await whenReady(host);
  const bridge = {
    onEvent(callback) {
      listeners.add(callback);
      for (const event of early.splice(0)) callback(event);
      return () => listeners.delete(callback);
    },
  };
  for (const name of BRIDGE_CALLS) bridge[name] = (...args) => host.pywebview.api[name](...args);
  return bridge;
}
