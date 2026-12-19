// The settings panel with the keyboard only. Not in the gate: `node --test tests/v2/ui/comfort.browser.mjs`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { openPage } from "./browser.mjs";

let page;
before(async () => { page = await openPage(); });
after(() => page?.close());
const css = (name) => page.js(`getComputedStyle(document.documentElement).getPropertyValue("${name}").trim()`);
const opened = () => page.js(`document.getElementById("comfort").open`);

test("it opens, moves by Tab in the order of the page, and Esc gives the focus back", async () => {
  await page.type("Je sui contant de voir le maire.");
  await page.press("Control+Enter");
  await page.until(`document.querySelectorAll(".mark").length === 3`);
  await page.press("Shift+Tab", 2);
  assert.equal(await page.focused(), "settings");
  await page.press("Enter");
  assert.equal(await opened(), true);
  assert.equal(await page.focused(), "close");
  await page.press("Tab");
  assert.equal(await page.js("document.activeElement.value"), "creme");
  await page.press("Escape");
  assert.deepEqual([await opened(), await page.focused()], [false, "settings"]);
});

test("theme, font and sizes act at once, and touch neither the text nor the decisions", async () => {
  await page.js(`document.querySelector(".mark").click()`);
  await page.js(`document.querySelector("#card .own").click()`);
  const same = async () => [await page.js(`document.getElementById("editor").value`), await page.text("#result")];
  const before = await same();
  assert.match(before[1], /^Je sui content/);
  await page.js(`document.getElementById("settings").focus()`);
  await page.press("Enter");
  await page.press("Tab");
  await page.press("ArrowRight", 2);
  assert.equal(await page.js("document.documentElement.dataset.theme"), "sombre");
  assert.equal(await css("--page"), "#211345");
  await page.press("Tab");
  assert.equal(await page.js("document.activeElement.value"), "lexend");
  await page.press("ArrowRight");
  assert.equal(await page.js("document.documentElement.dataset.font"), "atkinson");
  assert.deepEqual(await same(), before);
  await page.press("Tab");
  assert.equal(await page.focused(), "set-font_size");
  await page.press("ArrowRight", 4);
  assert.equal(await css("--size"), "24px");
  assert.equal(await page.js(`document.getElementById("set-font_size").getAttribute("aria-valuetext")`), "24 px");
  await page.press("Tab");
  await page.press("ArrowRight");
  assert.equal(await css("--leading"), "1.9");
  assert.deepEqual(await same(), before);
});

test("the three fonts are painted from ui/fonts, also in bold, with every letter and sign of French", async () => {
  await page.send("DOM.enable");
  await page.send("CSS.enable");
  await page.js(`document.body.insertAdjacentHTML("beforeend", "<p id=probe style='font-family:var(--font)'>éèêëàâùûîïôçœæ ÉÈÀÇŒ «»’–…?! 0123456789 <b>Écœuré ça</b></p>")`);
  for (const id of ["lexend", "atkinson", "opendyslexic"]) {
    await page.js(`document.querySelector("input[value=${id}]").click()`);
    await page.js("document.body.offsetHeight, document.fonts.ready.then(() => true)");
    const { root } = await page.send("DOM.getDocument");
    for (const selector of ["#probe", "#probe b"]) {
      const { nodeId } = await page.send("DOM.querySelector", { nodeId: root.nodeId, selector });
      const { fonts } = await page.send("CSS.getPlatformFontsForNode", { nodeId });
      assert.ok(fonts.length && fonts.every((font) => font.isCustomFont), `${id} ${selector}: ${JSON.stringify(fonts)}`);
    }
  }
  await page.js("document.getElementById('probe').remove()");
});

test("calm: the same switch in the bar and in the settings, and nothing moves", async () => {
  const state = () => page.js(`[document.getElementById("calm").getAttribute("aria-pressed"), document.getElementById("still").checked, document.documentElement.dataset.calm, getComputedStyle(document.querySelector("#mascot > svg")).animationName]`);
  assert.deepEqual(await state(), ["false", false, "false", "nod"]);
  await page.js(`document.getElementById("still").click()`);
  assert.deepEqual(await state(), ["true", true, "true", "none"]);
  await page.js(`document.getElementById("calm").click()`);
  assert.deepEqual(await state(), ["false", false, "false", "nod"]);
  await page.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  await page.until(`document.getElementById("calm").disabled`);
  assert.deepEqual(await state(), ["true", true, "true", "none"]);
  await page.send("Emulation.setEmulatedMedia", { features: [] });
  await page.until(`!document.getElementById("calm").disabled`);
});

test("one button brings the first settings back", async () => {
  await page.js(`document.getElementById("reset").click()`);
  assert.deepEqual([await css("--size"), await page.js("document.documentElement.dataset.theme")], ["20px", "creme"]);
  assert.match(await page.text("#comfort-status"), /réglages de départ/);
});

test("words of the dictionary can be seen and removed", async () => {
  await page.press("Escape");
  await page.js(`document.querySelectorAll(".mark")[1].click()`);
  await page.js(`document.getElementById("save").click()`);
  await page.until(`document.getElementById("status").textContent.includes("dictionnaire")`);
  await page.js(`document.getElementById("settings").click()`);
  await page.until(`document.querySelectorAll("#words-list li").length === 1`);
  assert.equal(await page.text("#comfort-status"), "");
  await page.js(`document.querySelector("#words-list button").focus()`);
  assert.equal(await page.js(`document.activeElement.getAttribute("aria-label")`), "Retirer « contant »");
  await page.press("Enter");
  await page.until(`document.querySelectorAll("#words-list li").length === 0`);
  assert.equal(await page.focused(), "words-title");
  assert.match(await page.text("#comfort-status"), /a été retiré/);
});

test("nothing is wider than the window, from the smallest one to the biggest text", async () => {
  await page.press("Escape");
  for (const [width, height, size] of [[640, 480, 20], [1100, 760, 40], [1920, 1040, 20]]) {
    await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await page.js(`(i => { i.value = ${size}; i.dispatchEvent(new Event("input", { bubbles: true })); })(document.getElementById("set-font_size"))`);
    await page.sleep(60);
    for (const font of ["lexend", "atkinson", "opendyslexic", "system"]) {       // each one has its own width
      await page.js(`document.querySelector("input[value=${font}]").click()`);
      await page.js("document.body.offsetHeight, document.fonts.ready.then(() => true)");
      assert.ok(await page.js("document.documentElement.scrollWidth <= innerWidth"), `${width} at ${size} in ${font}`);
      const wide = await page.js(`(() => { const panel = document.getElementById("comfort"); panel.showModal(); const more = panel.scrollWidth - panel.clientWidth; panel.close(); return more; })()`);
      assert.equal(wide, 0, `the settings, ${width} at ${size} in ${font}`);
    }
  }
});

test("moving a slider over 10.000 characters, one mistake every 70, keeps the frames coming", async () => {
  const slowest = await page.js(`(async () => {
    const editor = document.getElementById("editor"), size = document.getElementById("set-font_size");
    const clean = "Le petit chat dort sur le canapé depuis hier soir et personne ne veut le réveiller. ";
    editor.value = (clean + "Je sui contant de voir le maire. " + clean).repeat(50);
    document.getElementById("correct").click();
    await new Promise((r) => setTimeout(r, 700));
    const times = [];
    for (let i = 0; i < 30; i += 1) {
      size.value = 18 + i % 12;
      const start = performance.now();
      size.dispatchEvent(new Event("input", { bubbles: true }));
      document.body.offsetHeight;
      times.push(performance.now() - start);
      await new Promise(requestAnimationFrame);
    }
    times.sort((a, b) => a - b);
    return [times[15], times[29], document.querySelectorAll(".mark").length];
  })()`);
  console.log("ms per change, median and worst; marks:", slowest);
  assert.ok(slowest[0] < 33, `${slowest}`);           // 7,5 ms alone; twice a frame of 60 Hz when the computer is busy
});

test("no errors in the console", () => assert.deepEqual(page.errors, []));
