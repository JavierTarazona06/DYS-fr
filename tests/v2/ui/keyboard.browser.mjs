// The whole window without a mouse, and what a screen reader is told: `node --test tests/v2/ui/*.browser.mjs`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

// Everything said in the live region, in order. And a voice that says nothing, for « Écouter ».
const INIT = `
  navigator.clipboard.writeText = async (t) => { window.copied = t; };
  window.said = []; window.spoken = [];
  // Where the line of messages begins: nothing with the focus may be under it.
  window.bar = () => document.querySelector("#status:not(:empty):not(.sr)")?.getBoundingClientRect().top ?? innerHeight;
  addEventListener("DOMContentLoaded", () => {
    const status = document.getElementById("status");
    new MutationObserver(() => { if (status.textContent) window.said.push(status.textContent); }).observe(status, { childList: true, characterData: true, subtree: true });
  });
  Object.defineProperty(window, "speechSynthesis", { value: Object.assign(new EventTarget(), {
    getVoices: () => [{ name: "Test", lang: "fr-FR", localService: true, default: true }], speak: (u) => window.spoken.push(u.text), cancel() {} }) });
  window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
`;
let page;
before(async () => { page = await openPage({ init: INIT, height: 620 }); });
after(() => page?.close());

/** What has the focus: a readable name, if one can see it, and if something covers it. */
const focus = () => page.js(`(() => {
  const e = document.activeElement;
  if (!e || e === document.body) return { name: "", shown: true, free: true };
  const box = [...e.getClientRects()].at(-1), style = getComputedStyle(e);
  const over = document.elementFromPoint(box.left + box.width / 2, box.top + Math.min(box.height / 2, 10));
  return {
    name: e.id || e.name || e.textContent.trim().slice(0, 40), mark: e.classList.contains("mark"), text: e.textContent.trim(),
    shown: style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 2,
    free: box.top >= 0 && box.bottom <= innerHeight && (e.id === "editor" || !!over && (e.contains(over) || over.contains(e))) && (e.closest("dialog") || e.id === "editor" || box.bottom <= window.bar() + 1),
  };
})()`);

/** Presses a key until `want` has the focus, and checks every stop on the way. */
async function go(key, want, most = 30) {
  const seen = [];
  for (let i = 0; i < most; i += 1) {
    await page.press(key);
    const now = await focus();
    seen.push(now.name);
    assert.ok(now.shown, `no visible focus on «${now.name}»`);
    assert.ok(now.free, `«${now.name}» has the focus out of sight`);
    if (want(now)) return now;
  }
  throw new Error(`never reached: ${seen.join(" › ")}`);
}
const said = () => page.js("window.said.splice(0)");

test("before any correction Tab only finds what works", async () => {
  const seen = [];
  for (let i = 0; i < 8 && seen.at(-1) !== "editor"; i += 1) {
    await page.press("Tab");
    seen.push((await focus()).name);
  }
  assert.deepEqual(seen.filter(Boolean), ["Écrire mon texte", "customize", "calm", "settings", "example", "editor"]);
  await page.js("document.getElementById('editor').focus()");
});

test("write, correct, and hear the outcome without losing the caret", async () => {
  await page.type("👋 Je sui contant. Il fait bau. Les enfant joue dehor.");
  await said();
  await page.press("Control+Enter");
  await page.until("window.said.some((s) => /corrections? faite/.test(s))");
  assert.equal(await page.focused(), "editor");
  assert.match((await said())[0], /Correction en cours/);
});

test("the improved sentence is told at most once more, and only if the count changes", async () => {
  await page.until("document.getElementById('result').innerText.includes('Il fait beau.')");
  await page.sleep(2000);
  const more = await said();
  assert.ok(more.length <= 1, more.join(" | "));
  assert.equal(await page.focused(), "editor");
});

test("Tab reaches the corrected words once, and the arrows go through them", async () => {
  const first = await go("Tab", (f) => f.mark);
  const second = await go("ArrowRight", (f) => f.mark, 1);
  assert.notEqual(first.text, second.text);
  await go("End", (f) => f.mark, 1);
  assert.equal((await go("Home", (f) => f.mark, 1)).text, first.text);
});

test("a card opens with Enter, Escape brings back the word, and a decision is told", async () => {
  const word = (await focus()).text;
  await page.press("Enter");
  assert.ok(await page.js("document.getElementById('card').open && document.getElementById('card').contains(document.activeElement)"));
  assert.ok((await focus()).free);
  await page.press("Escape");
  assert.deepEqual([(await focus()).text, await page.js("document.getElementById('card').open")], [word, false]);
  await page.press("Enter");
  await said();
  await go("Tab", (f) => f.name.startsWith("Garder «"));
  await page.press("Enter");
  await page.until("window.said.some((s) => /est gardé/.test(s))");
  assert.ok((await focus()).mark);
});

test("Tab stays inside an open card, and closing it goes back to the word", async () => {
  const word = (await focus()).text;
  await page.press("Enter");
  for (const way of ["Tab", "Shift+Tab"]) for (let i = 0; i < 6; i += 1) {
    await page.press(way);
    assert.ok(await page.js("document.activeElement === document.body || document.getElementById('card').contains(document.activeElement)"));
  }
  await page.js("document.getElementById('dismiss').click()");
  assert.deepEqual([(await focus()).text, await page.js("document.getElementById('card').open")], [word, false]);
});

test("copy and listen; copying twice is told twice", async () => {
  await page.js("document.querySelector('.mark[tabindex=\"0\"]').focus()");
  await go("Tab", (f) => f.name === "copy");
  await said();
  await page.press("Enter");
  await page.until("window.said.length === 1");
  await page.press("Enter");
  await page.until("window.said.length === 2");
  assert.deepEqual((await said()).map((s) => /copié/.test(s)), [true, true]);
  await go("Tab", (f) => f.name === "listen");
  await page.press(" ");
  await page.until("window.spoken.length === 1");
  await page.press("Escape");
  assert.equal(await page.text("#listen"), "Écouter");
});

test("the settings open, change with the arrows and give the focus back", async () => {
  await go("Shift+Tab", (f) => f.name === "settings");
  await page.press("Enter");
  assert.equal(await page.focused(), "close");
  await page.press("Tab");
  const before = await page.js("document.documentElement.dataset.theme");
  await page.press("ArrowRight");
  assert.notEqual(await page.js("document.documentElement.dataset.theme"), before);
  for (let i = 0; i < 12; i += 1) {
    await page.press("Tab");
    const now = await focus();
    assert.ok(now.shown && now.free, `«${now.name}» in the settings`);
    if (now.name === "reset") break;
  }
  await page.press("Escape");
  assert.equal(await page.focused(), "settings");
  await page.press("Enter");
  await go("Tab", (f) => f.name === "reset");
  for (let i = 0; i < 3; i += 1) {                          // round and round inside, never on the page behind
    await page.press("Tab");
    assert.ok(await page.js("document.activeElement === document.body || document.getElementById('comfort').contains(document.activeElement)"));
  }
  await page.press("Escape");
  assert.equal(await page.focused(), "settings");
});

test("Tab goes round the whole page and never gets stuck", async () => {
  const seen = new Set();
  for (let i = 0; i < 40; i += 1) {
    await page.press("Tab");
    seen.add((await focus()).name);
  }
  for (const id of ["customize", "calm", "settings", "example", "editor", "correct", "copy", "listen"]) assert.ok(seen.has(id), `${id} not in ${[...seen].join(", ")}`);
});

test("the doubts are answered one after another without going back to look for them", async () => {
  await page.js("document.getElementById('editor').focus(); document.getElementById('editor').select()");
  await page.type("Le poisson est dans le champ. Il est tro loin.");
  await page.press("Control+Enter");
  await page.until("document.querySelectorAll('.mark.doubt').length === 2");
  await page.sleep(1500);                                  // the improved sentences are in
  await go("Tab", (f) => f.text === "poisson");
  await said();
  await page.press("Enter");
  assert.equal((await focus()).name, "poison");
  await page.press("Enter");
  const chosen = await focus();
  assert.ok(chosen.free && chosen.shown && chosen.mark);
  assert.equal(chosen.text, "poison");
  assert.equal((await go("ArrowRight", (f) => f.mark, 1)).text, "champ");
  await page.press("Enter");
  await go("Tab", (f) => f.name.startsWith("Garder «"), 1);
  await page.press("Enter");
  assert.equal(await page.js("document.querySelector('.mark.doubt')"), null);
  assert.deepEqual((await said()).map((s) => s.match(/« (.+) »/)[1]), ["poison", "champ"]);
  assert.match(await page.text("#result"), /Le poison est dans le champ/);
});

test("everything one can use has a name and a role, and the headings are in order", async () => {
  await page.send("Accessibility.enable");
  const { nodes } = await page.send("Accessibility.getFullAXTree");
  const value = (node, name) => node.properties?.find((p) => p.name === name)?.value.value;
  const usable = nodes.filter((n) => !n.ignored && value(n, "focusable") && !["RootWebArea", "WebArea"].includes(n.role?.value));
  assert.ok(usable.length >= 6);
  for (const node of usable) {
    assert.ok(node.name?.value.trim(), `without a name: ${node.role?.value}`);
    assert.ok(!["generic", "none"].includes(node.role?.value), `without a role: ${node.name.value}`);
  }
  const levels = nodes.filter((n) => !n.ignored && n.role?.value === "heading").map((n) => value(n, "level"));
  assert.equal(levels[0], 1);
  levels.reduce((a, b) => { assert.ok(b <= a + 1, `headings ${levels}`); return b; });
  assert.equal(nodes.filter((n) => !n.ignored && n.role?.value === "main").length, 1);
});

test("nothing is lost at 200 % and 400 % of zoom, nor with the colours of Windows", async () => {
  for (const width of [550, 320]) {
    await page.send("Emulation.setDeviceMetricsOverride", { width, height: 620, deviceScaleFactor: 1, mobile: false });
    assert.ok(await page.js("document.documentElement.scrollWidth <= innerWidth"), `sideways scroll at ${width}`);
  }
  await page.send("Emulation.setDeviceMetricsOverride", { width: 1100, height: 620, deviceScaleFactor: 1, mobile: false });
  await page.send("Emulation.setEmulatedMedia", { features: [{ name: "forced-colors", value: "active" }] });
  const lines = await page.js("[...document.querySelectorAll('.mark')].map((e) => getComputedStyle(e).textDecorationLine)");
  assert.ok(lines.length && lines.every((line) => line.includes("underline")));
  await page.send("Emulation.setEmulatedMedia", { features: [] });
});

test("in every size, each stop of Tab has a name, a visible ring, and nothing over it", async () => {
  await page.js(`(() => { const e = document.getElementById("editor"); e.value = "Hier je sui contant de voir le maire. Il mange du poisson. ".repeat(3); e.dispatchEvent(new Event("input")); })()`);
  await page.press("Control+Enter");
  await page.until(`document.querySelectorAll(".mark.doubt").length === 6`);
  for (const [width, height, size] of [[1000, 620, 20], [500, 480, 20], [1100, 760, 40]]) {
    await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await page.js(`(i => { i.value = ${size}; i.dispatchEvent(new Event("input", { bubbles: true })); })(document.getElementById("set-font_size"))`);
    await page.js(`scrollTo(0, 0); document.querySelector(".skip").focus()`);
    const wrong = [];
    let stops = 0;
    for (; stops < 40; stops += 1) {
      await page.press("Tab");
      const stop = await page.js(`(() => {
        const e = document.activeElement;
        if (e === document.body) return null;
        const box = (e.type === "checkbox" ? e.closest("label") : e).getBoundingClientRect();
        const over = document.elementFromPoint(box.left + 6, Math.min(box.bottom, innerHeight) - 6);
        return { name: (e.labels?.[0]?.innerText ?? e.getAttribute("aria-label") ?? e.innerText).trim(), ring: getComputedStyle(e).outlineStyle !== "none",
          free: box.top >= 0 && (e.id === "editor" || (box.bottom <= window.bar() + 1 && (e.contains(over) || over?.contains(e)))),
          big: box.width >= 24 && box.height >= 24 };
      })()`);
      if (!stop) break;
      if (!(stop.name && stop.ring && stop.free && stop.big)) wrong.push({ width, size, ...stop });
    }
    assert.deepEqual(wrong, []);
    assert.ok(stops >= 8 && stops < 40, `${stops} stops at ${width}`);
  }
});

test("the marks say what they are, without the « ? » that one sees", async () => {
  await page.js(`document.querySelector(".mark").focus()`);
  await page.press("ArrowRight");
  const hint = () => page.js(`document.querySelector(".with-keys").checkVisibility()`);
  assert.equal(await hint(), true);
  const { nodes } = await page.send("Accessibility.getFullAXTree");
  const buttons = nodes.filter((n) => !n.ignored && n.role?.value === "button").map((n) => `${n.name.value}, ${n.description?.value ?? ""}`);
  assert.ok(buttons.includes("suis, corrigé, tu avais écrit sui"), buttons.join(" | "));
  assert.ok(buttons.includes("maire, à vérifier"), buttons.join(" | "));
  await page.press("Tab");
  assert.equal(await hint(), false);
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
