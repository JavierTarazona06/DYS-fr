// The optional AI in the real page: download, turn on, and the notice while it reads. Not in the gate: `node --test tests/v2/ui/ai.browser.mjs`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
before(async () => { page = await openPage(); });
after(() => page?.close());
const seen = (id) => page.js(`document.getElementById("${id}").checkVisibility()`);
const status = () => page.js(`document.getElementById("status").textContent`);

test("the status says that the AI is reading, and then the end with the total", async () => {
  await page.type("Il fait bau. Je sui contant.");
  await page.press("Control+Enter");
  await page.until(`document.getElementById("status").textContent.includes("L’IA relit")`);
  assert.match(await status(), /^3 corrections faites\. L’IA relit votre texte…$/);
  await page.until(`document.getElementById("status").textContent.startsWith("L’IA a fini")`);
  assert.match(await status(), /3 corrections faites\.$/);
  assert.equal(await page.js(`document.getElementById("result").textContent`), "Il fait beau. Je suis content.");
});

test("an AI that falls does not say that it has finished", async () => {
  await page.type(" (panne)");
  await page.press("Control+Enter");
  await page.until(`document.getElementById("status").textContent.includes("L’IA relit")`);
  await page.until(`!document.getElementById("status").textContent.includes("L’IA relit")`);
  assert.match(await status(), /^L’IA n’a pas pu tout relire\. Votre correction reste là\. \d corrections? faites?\./);
});

test("with the keyboard: download, and the box takes the place of the button, already on", async () => {
  await page.js(`document.getElementById("settings").click()`);
  await page.until(`document.getElementById("ai").hidden === false`);
  assert.deepEqual([await seen("ai-get"), await seen("ai-wait"), await seen("ai-on")], [true, false, false]);
  await page.js(`document.querySelector("#ai-get button").focus()`);
  await page.press("Enter");
  await page.until(`document.getElementById("ai-wait").checkVisibility()`);
  assert.equal(await page.focused(), "Arrêter");
  await page.until(`document.getElementById("ai-on").checkVisibility()`);
  assert.equal(await page.js(`document.activeElement === document.querySelector("#ai-on input")`), true);
  assert.equal(await page.js(`document.querySelector("#ai-on input").checked`), true);
  await page.press(" ");
  assert.equal(await page.js(`document.querySelector("#ai-on input").checked`), false);
  assert.deepEqual(page.errors ?? [], []);
});
