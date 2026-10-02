// Drives the real page in a headless Edge, against the fake bridge. No dependencies: Node speaks CDP by itself.
// `node tests/v2/ui/browser.mjs [port]` only serves ui/, to look at it in a browser.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const UI = fileURLToPath(new URL("../../../ui/", import.meta.url));
const EDGE = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2" };
const CODES = { Enter: 13, Tab: 9, Escape: 27, " ": 32, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Home: 36, End: 35, Backspace: 8 };
export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function serve(port = 0) {
  const server = createServer((request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname)).replace(/^[\\/]+/, "") || "index.html";
    try {
      const body = readFileSync(join(UI, path));
      response.writeHead(200, { "content-type": `${TYPES[extname(path)] ?? "application/octet-stream"}; charset=utf-8`, "cache-control": "no-store" }).end(body);
    } catch {
      response.writeHead(404).end();
    }
  });
  return new Promise((resolve) => server.listen(port, "127.0.0.1", () => resolve(server)));
}

/** Opens the page. `init` is JavaScript that runs before it, to replace pieces of the browser. */
export async function openPage({ init = "", width = 1100, height = 760 } = {}) {
  if (!EDGE) throw new Error("Edge is not installed");
  const server = await serve();
  const profile = mkdtempSync(join(tmpdir(), "dysfr-ui-"));
  const edge = spawn(EDGE, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
    "--disable-extensions", "--disable-gpu", "--disable-background-networking", "--mute-audio", "about:blank"], { stdio: "ignore" });
  let socket;
  async function close() {
    try { await send("Browser.close"); } catch { edge.kill(); }
    socket?.close();
    server.close();
    for (let i = 0; i < 20; i += 1) {
      try { rmSync(profile, { recursive: true, force: true }); return; } catch { await sleep(150); }
    }
  }
  let id = 0;
  const waiting = new Map();
  const errors = [];
  function send(method, params = {}) {
    return Promise.race([new Promise((_, reject) => { setTimeout(() => reject(new Error(`${method}: no answer`)), 10_000).unref(); }), new Promise((resolve, reject) => {
      waiting.set(id += 1, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    })]);
  }
  try {
    const active = join(profile, "DevToolsActivePort");
    for (let i = 0; !existsSync(active) && i < 150; i += 1) await sleep(100);
    await sleep(100);
    const devtools = `http://127.0.0.1:${readFileSync(active, "utf8").split("\n")[0]}`;
    const target = (await (await fetch(`${devtools}/json`)).json()).find((t) => t.type === "page");
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve) => { socket.onopen = resolve; });
    socket.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
      if (message.method === "Log.entryAdded" && message.params.entry.level === "error") errors.push(`${message.params.entry.text} ${message.params.entry.url ?? ""}`);
      const call = waiting.get(message.id);
      waiting.delete(message.id);
      if (call) message.error ? call.reject(new Error(message.error.message)) : call.resolve(message.result);
    };
    for (const domain of ["Page", "Runtime", "Log"]) await send(`${domain}.enable`);
    await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await send("Emulation.setFocusEmulationEnabled", { enabled: true });
    if (init) await send("Page.addScriptToEvaluateOnNewDocument", { source: init });
    await send("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/index.html` });

    const page = {
      errors, send, close, sleep,
      async js(expression) {
        const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true });
        if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
        return result.value;
      },
      async until(expression, ms = 5000) {
        for (const end = Date.now() + ms; Date.now() < end; await sleep(25)) {
          const value = await page.js(expression).catch(() => null);
          if (value) return value;
        }
        throw new Error(`never true: ${expression}\n${errors.join("\n")}`);
      },
      type: (text) => send("Input.insertText", { text }),
      /** "Tab", "Shift+Tab", "Control+Enter"… as trusted keyboard events. */
      async press(keys, times = 1) {
        const parts = keys === " " ? [" "] : keys.split("+");
        const key = parts.at(-1);
        const has = (name) => parts.slice(0, -1).includes(name);
        const modifiers = (has("Control") ? 2 : 0) + (has("Shift") ? 8 : 0);
        const event = { key, code: key === " " ? "Space" : key.length === 1 ? `Key${key.toUpperCase()}` : key, modifiers, windowsVirtualKeyCode: CODES[key] ?? key.toUpperCase().charCodeAt(0) };
        const text = has("Control") ? undefined : key === "Enter" ? "\r" : key.length === 1 ? key : undefined;
        for (let i = 0; i < times; i += 1) {
          await send("Input.dispatchKeyEvent", { type: text ? "keyDown" : "rawKeyDown", ...event, text });
          await send("Input.dispatchKeyEvent", { type: "keyUp", ...event });
        }
      },
      text: (selector) => page.js(`document.querySelector(${JSON.stringify(selector)})?.innerText ?? null`),
      focused: () => page.js("(e => e && (e.id || e.dataset?.role || e.textContent.trim().slice(0, 60) || e.tagName))(document.activeElement)"),
      async screenshot(path) {
        const { writeFileSync } = await import("node:fs");
        writeFileSync(path, Buffer.from((await send("Page.captureScreenshot", { format: "png" })).data, "base64"));
      },
    };
    await page.until("document.documentElement.dataset.ready");
    return page;
  } catch (error) {
    await close();
    throw error;
  }
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replaceAll("\\", "/").split("/").pop())) {
  const server = await serve(Number(process.argv[2] ?? 8199));
  console.log(`http://127.0.0.1:${server.address().port}/`);
}
