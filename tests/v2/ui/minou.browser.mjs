// « Mon Minou » in the real page, with the keyboard: `node --test tests/v2/ui/minou.browser.mjs`. Not in the gate.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
before(async () => { page = await openPage(); });
after(() => page?.close());
const worn = () => page.js("[...document.querySelectorAll('#wardrobe input:checked')].map((e) => e.value).join(' ')");
const cat = () => page.js("document.getElementById('mascot').innerHTML");
const open = () => page.js("document.getElementById('wardrobe').open");

test("trying things on changes only the picture of the dialog, and Escape forgets them", async () => {
  const before = await cat();
  await page.js("document.getElementById('customize').focus()");
  await page.press("Enter");
  assert.deepEqual([await open(), await worn(), await page.focused()], [true, "round none violet", "cancel-look"]);
  const first = await page.js("document.getElementById('portrait').innerHTML");
  await page.press("Tab", 2);
  assert.equal(await page.js("document.activeElement.value"), "round");
  await page.press("ArrowRight");
  await page.press("Tab");
  await page.press("ArrowRight");
  assert.equal(await worn(), "square beret violet");
  assert.notEqual(await page.js("document.getElementById('portrait').innerHTML"), first);
  assert.equal(await cat(), before);
  await page.press("Escape");
  assert.deepEqual([await open(), await page.focused(), await cat()], [false, "customize", before]);
  await page.press("Enter");
  assert.equal(await worn(), "round none violet");
});

test("the five faces can be seen, and are told", async () => {
  const names = [];
  for (let i = 0; i < 5; i += 1) {
    await page.js("document.getElementById('pose').click()");
    names.push(await page.text("#pose-name"));
  }
  assert.deepEqual(names, ["Je réfléchis…", "Corrigé !", "Un doute ?", "J’écoute", "Prêt"]);
});

test("« Garder ce Minou » puts it over the page and saves it with the settings", async () => {
  const before = await cat();
  for (const value of ["square", "magic", "green"]) await page.js(`document.querySelector("#wardrobe input[value=${value}]").click()`);
  await page.js("document.getElementById('save-look').click()");
  assert.equal(await open(), false);
  assert.notEqual(await cat(), before);
  assert.match(await page.js("document.getElementById('status').textContent"), /est gardé/);
  await page.js("document.getElementById('customize').click()");
  assert.equal(await worn(), "square magic green");
});

test("« Minou d’origine » is one more thing to try: it counts when it is kept", async () => {
  await page.js("document.getElementById('reset-look').click()");
  assert.equal(await worn(), "round none violet");
  assert.match(await page.js("document.getElementById('look-status').textContent"), /pelage violet/);
  await page.press("Escape");
  await page.js("document.getElementById('customize').click()");
  assert.equal(await worn(), "square magic green");
  await page.press("Escape");
});

test("the first settings of the page do not touch Minou", async () => {
  await page.js("document.getElementById('settings').click(); document.getElementById('reset').click(); document.getElementById('close').click()");
  await page.js("document.getElementById('customize').click()");
  assert.equal(await worn(), "square magic green");
  await page.press("Escape");
});

test("what was saved is there from the first paint", async () => {
  const settings = encodeURIComponent(JSON.stringify({ theme: "sombre", font: "atkinson", calm: true, pet_coat: "ginger", pet_hat: "beret", pet_glasses: "none" }));
  await page.send("Page.navigate", { url: `${await page.js("location.origin")}/index.html?settings=${settings}` });
  await page.until("location.search && document.getElementById('mascot')?.firstChild");
  const [theme, font] = await page.js("[document.documentElement.dataset.theme, document.documentElement.dataset.font]");
  assert.deepEqual([theme, font, (await cat()).includes("#792339"), (await cat()).includes("#bc145f")], ["sombre", "atkinson", true, true]);
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
