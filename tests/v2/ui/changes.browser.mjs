// The corrections in a real browser, only with the keyboard: `node --test tests/v2/ui/*.browser.mjs`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
const result = () => page.js("document.getElementById('result').innerText.replaceAll('?', '')");
// The event that Ctrl+C sends, with a clipboard of its own: a test never touches the one of the person.
const copied = () => page.js(`(() => {
  const result = document.getElementById("result"), clipboardData = new DataTransfer();
  if (getSelection().isCollapsed && document.querySelector(".mark del")) getSelection().selectAllChildren(result);
  const handled = !result.dispatchEvent(new ClipboardEvent("copy", { clipboardData, bubbles: true, cancelable: true }));
  return { text: clipboardData.getData("text/plain"), types: [...clipboardData.types], handled };
})()`);
const cardOpen = () => page.js("document.getElementById('card').matches(':popover-open')");
before(async () => {
  page = await openPage();
  await page.type("Je sui contant. Naël mange un poisson. Il fait bau. Le bau est un tro.");
  await page.press("Control+Enter");
  await page.until("document.querySelectorAll('.mark').length === 6");
  await page.until("document.getElementById('result').innerText.includes('Il fait beau')", 8000);
});
after(() => page?.close());

test("one Tab reaches the marks and the arrows walk along them", async () => {
  await page.js("document.getElementById('correct').focus()");
  await page.press("Tab");
  assert.equal(await page.focused(), "suis");
  await page.press("ArrowRight");
  assert.equal(await page.focused(), "content");
  await page.press("End");
  assert.equal(await page.focused(), "trop");
  await page.press("ArrowRight");
  assert.equal(await page.focused(), "trop");
  await page.press("Tab");
  assert.equal(await page.focused(), "copy");
  await page.press("Shift+Tab");
  assert.equal(await page.focused(), "trop");
});

test("Enter opens the card, Escape closes it and the focus comes back to the word", async () => {
  await page.press("Home");
  await page.press("Enter");
  assert.ok(await cardOpen());
  assert.equal(await page.js("document.activeElement.getAttribute('aria-pressed')"), "true");
  await page.press("Escape");
  await page.until("document.activeElement.textContent === 'suis'");
  assert.ok(!(await cardOpen()));
});

test("«Garder mon mot» undoes one correction and leaves the others", async () => {
  await page.press("Enter");
  await page.press("Tab");
  assert.match(await page.focused(), /Garder mon mot : sui/);
  await page.press("Enter");
  await page.until("document.activeElement.textContent === 'sui'");
  assert.match(await result(), /^Je sui content\./);
  assert.match(await page.text("#status"), /Votre mot « sui » est gardé/);
  await page.press("Enter");
  await page.js("document.querySelector('#card .word').click()");
  assert.match(await result(), /^Je suis content\./);
});

test("another word can be chosen", async () => {
  await page.press("ArrowRight");
  await page.press(" ");
  await page.press("Tab");
  assert.equal(await page.focused(), "comptant");
  await page.press("Enter");
  assert.match(await result(), /^Je suis comptant\./);
});

test("a doubt is answered from the tray and disappears from it", async () => {
  assert.match(await page.text(".tray h3"), /1 mot à vérifier/);
  await page.js("document.querySelector('.tray button.word').focus()");
  await page.press("Enter");
  assert.match(await result(), /mange un poison\./);
  assert.ok(await page.js("document.querySelector('.tray').hidden"));
  assert.equal(await page.focused(), "copy");
});

test("«Ne plus jamais corriger» keeps every copy of the word and saves it", async () => {
  await page.js("[...document.querySelectorAll('.mark')].at(-2).click()");
  await page.js("document.querySelector('#card .quiet').click()");
  await page.until("document.getElementById('status').innerText.includes('dictionnaire')");
  assert.match(await result(), /Il fait bau\. Le bau est/);
});

test("the person's words can be shown, but they are not part of the text to select", async () => {
  await page.js("document.getElementById('originals').click()");
  assert.equal(await page.js("document.querySelector('.mark del').textContent"), "sui");
  assert.equal(await page.js("getComputedStyle(document.querySelector('.mark del')).userSelect"), "none");
  assert.equal((await copied()).text, await page.js("[...document.getElementById('result').childNodes].map((n) => n.lastChild?.textContent ?? n.textContent).join('')"));
  await page.js("document.getElementById('originals').click()");
});

test("Ctrl+A and Ctrl+C on the corrected text take only the text, without its look", async () => {
  const added = "document.getElementById('result').append('\\nEt\u00a0: deux lignes.')";
  await page.js(`${added}, document.getElementById('result').focus()`);
  await page.press("Control+a");
  const text = await page.js("document.getElementById('result').textContent");
  assert.ok(text.includes("\nEt\u00a0:"));
  assert.deepEqual(await copied(), { text: text.replaceAll("\n", "\r\n"), types: ["text/plain"], handled: true });
  await page.js("document.getElementById('result').lastChild.remove()");
  await page.js("getSelection().collapseToStart()");
  assert.equal((await copied()).handled, false);         // nothing selected: what was on the clipboard stays
});

test("a better sentence that arrives with the card open does not move it", async () => {
  await page.js("document.getElementById('editor').value = ''; document.getElementById('editor').focus()");
  await page.type("Il fait bau temps.");
  await page.press("Control+Enter");
  await page.until("document.querySelectorAll('.mark').length === 1");
  await page.js("document.querySelector('.mark').click()");
  await page.sleep(1300);
  assert.ok(await cardOpen());
  assert.match(await page.text("#card h3"), /bal/);
  await page.press("Escape");
  await page.until("document.getElementById('result').innerText === 'Il fait beau temps.'");
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
