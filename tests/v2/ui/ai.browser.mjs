// The optional AI in the real page: download, turn on, and the notice while it reads. Not in the gate: `node --test tests/v2/ui/ai.browser.mjs`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
before(async () => { page = await openPage(); });
after(() => page?.close());
const seen = (id) => page.js(`document.getElementById("${id}").checkVisibility()`);
const status = () => page.js(`document.getElementById("status").textContent`);
const review = () => page.js(`document.getElementById("review").textContent`);

test("beside the result it says that the AI is reading, and then that it ended", async () => {
  await page.type("Il fait bau. Je sui contant.");
  await page.press("Control+Enter");
  await page.until(`document.getElementById("review").textContent === "L’IA relit ton texte…"`);
  assert.equal(await status(), "3 corrections faites.");
  await page.until(`document.getElementById("review").textContent === "L’IA a fini de relire."`);
  assert.equal(await status(), "3 corrections faites.");
  assert.equal(await page.js(`document.getElementById("result").textContent`), "Il fait beau. Je suis content.");
});

test("an AI that falls does not say that it has finished", async () => {
  await page.type(" (panne)");
  assert.equal(await review(), "");
  await page.press("Control+Enter");
  await page.until(`document.getElementById("review").textContent.includes("L’IA relit")`);
  await page.until(`!document.getElementById("review").textContent.includes("L’IA relit")`);
  assert.equal(await review(), "L’IA n’a pas pu tout relire. Ta correction reste là.");
});

test("with the keyboard: download, stop, go on, and the box takes the place of the button, already on", async () => {
  await page.js(`document.getElementById("settings").click()`);
  await page.until(`document.getElementById("ai").hidden === false`);
  assert.deepEqual([await seen("ai-get"), await seen("ai-wait"), await seen("ai-on")], [true, false, false]);
  await page.js(`document.getElementById("ai-download").focus()`);
  await page.press("Enter");
  await page.until(`document.getElementById("ai-wait").checkVisibility() && /[1-9]0 %/.test(document.getElementById("ai-percent").textContent)`);
  assert.equal(await page.focused(), "ai-stop");
  await page.press("Enter");
  await page.until(`document.getElementById("ai-get").checkVisibility()`);
  assert.match(await page.text("#ai-note"), /^Téléchargement en pause à \d0 %/);
  assert.deepEqual([await page.focused(), await page.text("#ai-download")], ["ai-download", "Reprendre le téléchargement"]);
  await page.press("Enter");
  await page.until(`document.getElementById("ai-on").checkVisibility()`);
  assert.deepEqual([await page.focused(), await page.js(`document.getElementById("ai-enabled").checked`)], ["ai-enabled", true]);
  await page.press(" ");
  assert.equal(await page.js(`document.getElementById("ai-enabled").checked`), false);
  assert.match(await page.text("#ai-note"), /désactivée/);
  assert.deepEqual(page.errors ?? [], []);
});
