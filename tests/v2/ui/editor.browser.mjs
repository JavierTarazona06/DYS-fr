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
  assert.match(await page.js("document.getElementById('editor').placeholder"), /sans penser aux fautes/);
  assert.equal(await page.focused(), "editor");
  assert.ok(await page.js("document.getElementById('copy').disabled"));
});

test("says from the start that the text stays on the computer, and still shows « Corriger »", async () => {
  assert.equal(await page.text("#privacy"), "Votre texte reste sur votre ordinateur.");
  const visible = (id) => page.js(`(({ top, bottom, height }) => height > 0 && top >= 0 && bottom <= innerHeight)(document.getElementById("${id}").getBoundingClientRect())`);
  assert.ok(await visible("privacy"));
  assert.ok(await visible("correct"));
});

test("asking for a correction of nothing explains what to do", async () => {
  await page.press("Control+Enter");
  assert.match(await page.text("#status"), /Écrivez ou collez/);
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
});

test("writing afterwards keeps the correction on screen and warns when copying", async () => {
  await page.type(" Une pome.");
  assert.match(await page.text("#status"), /a changé/);
  assert.match(await page.text("#result"), /Il fait beau/);
  await page.js("document.getElementById('copy').click()");
  await page.until("document.getElementById('status').innerText.includes('sans vos derniers changements')");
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

test("nothing scrolls sideways in a narrow window", async () => {
  await page.send("Emulation.setDeviceMetricsOverride", { width: 480, height: 700, deviceScaleFactor: 1, mobile: false });
  assert.ok(await page.js("document.documentElement.scrollWidth <= innerWidth"));
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
