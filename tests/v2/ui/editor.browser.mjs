// The editor in a real browser: `node --test tests/v2/ui/*.browser.mjs`. Not in the fast gate.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
before(async () => {
  page = await openPage({ init: "navigator.clipboard.writeText = async (t) => { window.copied = t; }" });
});
after(() => page?.close());

test("opens empty, with a guide and the caret in the editor", async () => {
  assert.equal(await page.js("document.getElementById('editor').value"), "");
  assert.match(await page.js("document.getElementById('editor').placeholder"), /Prends ton temps/);
  assert.equal(await page.focused(), "editor");
  assert.deepEqual(await page.js("['copy', 'listen', 'correct'].map((id) => document.getElementById(id).disabled)"), [true, true, true]);
});

test("says from the start that the text stays on the computer, and still shows « Corriger »", async () => {
  assert.equal(await page.text("#privacy"), "Ton texte reste sur ton ordinateur.");
  const visible = (id) => page.js(`(({ top, bottom, height }) => height > 0 && top >= 0 && bottom <= innerHeight)(document.getElementById("${id}").getBoundingClientRect())`);
  assert.ok(await visible("privacy"));
  assert.ok(await visible("correct"));
});

test("asking for a correction of nothing explains what to do", async () => {
  await page.press("Control+Enter");
  assert.match(await page.text("#status"), /Écris ou colle/);
});

test("Ctrl+Enter corrects, the improved sentence arrives alone and the focus does not move", async () => {
  await page.type("👋 Je sui contant. Il fait bau.");
  await page.press("Control+Enter");
  await page.until("document.getElementById('result').innerText.includes('👋 Je suis content. Il fait bal.')");
  assert.match(await page.text("#status"), /3 corrections/);
  await page.until("document.getElementById('result').innerText.includes('Il fait beau.')");
  assert.equal(await page.focused(), "editor");
  assert.equal(await page.js("document.getElementById('editor').value"), "👋 Je sui contant. Il fait bau.");
});

test("copy gives the corrected text", async () => {
  await page.js("document.getElementById('copy').click()");
  await page.until("window.copied");
  assert.equal(await page.js("window.copied"), "👋 Je suis content. Il fait beau.");
  assert.match(await page.text("#status"), /copié/);
  assert.equal(await page.text("#copy"), "Copié !");
});

test("writing afterwards keeps the correction on screen and warns when copying", async () => {
  await page.type(" Une pome.");
  assert.match(await page.text("#status"), /a changé/);
  assert.match(await page.text("#result"), /Il fait beau/);
  await page.js("document.getElementById('copy').click()");
  await page.until("document.getElementById('status').innerText.includes('sans tes derniers changements')");
});

test("Ctrl+Z still undoes what was written", async () => {
  await page.js("document.getElementById('editor').focus(); document.execCommand('undo')");
  assert.ok(!(await page.js("document.getElementById('editor').value")).includes("pome"));
});

test("a file dropped on the window does not replace the page", async () => {
  const stopped = await page.js(`(() => {
    const data = new DataTransfer(); data.items.add(new File(["x"], "a.txt"));
    return ["editor", "result"].map((id) => !document.getElementById(id).dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: data })));
  })()`);
  assert.deepEqual(stopped, [true, true]);
});

test("« Nouveau texte » empties the page, and the text can still come back", async () => {
  const before = await page.js("document.getElementById('editor').value");
  await page.js("document.getElementById('example').click()");
  assert.deepEqual([await page.js("document.getElementById('editor').value"), await page.text("#result"), await page.focused()], ["", "Ton texte corrigé apparaîtra ici.", "editor"]);
  assert.deepEqual([await page.text("#example"), await page.text("#count"), await page.js("document.getElementById('copy').disabled")], ["Essayer un exemple", "0 mot", true]);
  assert.equal(await page.text("#status button"), "Reprendre mon texte");
  await page.js("document.querySelector('#status button').click()");
  assert.deepEqual([await page.js("document.getElementById('editor').value"), await page.text("#status")], [before, ""]);
});

test("the example is written and corrected with one click, and leaves nothing to come back to", async () => {
  await page.js("document.getElementById('editor').value = ''; document.getElementById('editor').dispatchEvent(new Event('input', { bubbles: true }))");
  await page.js("document.getElementById('example').click()");
  assert.match(await page.js("document.getElementById('editor').value"), /^Cette nuit, mon chat/);
  await page.until("document.getElementById('result').innerText.startsWith('Cette nuit')");
  await page.js("document.getElementById('example').click()");
  assert.equal(await page.js("document.querySelector('#status button')"), null);
});

test("nothing scrolls sideways in a narrow window", async () => {
  await page.send("Emulation.setDeviceMetricsOverride", { width: 480, height: 700, deviceScaleFactor: 1, mobile: false });
  assert.ok(await page.js("document.documentElement.scrollWidth <= innerWidth"));
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
