// The settings panel: colours, font, sizes, calm, how much to correct, and the personal dictionary.
// It only writes variables on <html>: the text, the corrections and the decisions never pass through here.
import { DEFAULT_SETTINGS } from "./contracts.js";
import { planet } from "./drawing.js";

/** @typedef {import("./contracts.js").Settings} Settings */

export const FONTS = { lexend: "DYS Lexend", atkinson: "DYS Atkinson", opendyslexic: "DYS OpenDyslexic" };
const FONT_NAMES = { lexend: "Lexend", atkinson: "Atkinson", opendyslexic: "OpenDyslexic", system: "Verdana" };
const THEMES = { creme: "Crème", clair: "Clair", sombre: "Sombre", contraste: "Contraste fort" };
const LARGE = 28;             // px: from here on the page goes to one column sooner
const percent = (value) => `${Math.round(value * 100)} %`;
// src/dysfr/app/settings.py has these same ends.
export const SLIDERS = {
  font_size: { label: "Taille du texte", min: 14, max: 40, step: 1, show: (value) => `${value} px` },
  line_height: { label: "Espace entre les lignes", min: 1.2, max: 3, step: 0.1, show: (value) => value.toFixed(1).replace(".", ",") },
  letter_spacing: { label: "Espace entre les lettres", min: 0, max: 0.3, step: 0.01, show: percent },
  word_spacing: { label: "Espace entre les mots", min: 0, max: 0.8, step: 0.04, show: percent },
};
/** Not Minou: « Mon Minou » has its own way back. */
const RESET = ["theme", "font", "level", "calm", "advanced_enabled", ...Object.keys(SLIDERS)];
const SAY = {
  reset: "Les réglages de départ sont remis. Tes mots sont gardés.",
  noWords: "Ton dictionnaire est vide pour le moment.",
  removed: (word) => `« ${word} » a été retiré.`,
  failed: "Le dictionnaire ne répond pas. Ferme les réglages, puis ouvre-les de nouveau.",
  calm: "Avec le mode calme, Minou change d’expression sans bouger.",
  calmBySystem: "Ton appareil a désactivé les animations. Minou peut toujours changer d’expression.",
};

/** What the page wears for some settings. `still`: Windows asks for no animations. @param {Settings} settings */
export function look({ theme, font, calm, font_size, line_height, letter_spacing, word_spacing }, still = false) {
  return {
    data: { theme, font, large: font_size > LARGE, calm: calm || still },
    variables: { "--size": `${font_size}px`, "--leading": `${line_height}`, "--letters": `${letter_spacing}em`, "--words": `${word_spacing}em` },
  };
}

/** The reading fonts whose files are there: one that is missing is not offered. */
export async function loadable(fonts) {
  const loads = Object.entries(FONTS).map(([id, family]) => fonts.load(`20px "${family}"`).then((faces) => faces.length > 0 && id, () => false));
  return (await Promise.all(loads)).filter(Boolean);
}

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { settings } = app;
  const page = document.documentElement;
  const $ = (id) => document.getElementById(id);
  const panel = $("comfort");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let fonts = Object.keys(FONTS);

  const radio = (name, value, label, before = "") => `<label><input type="radio" name="${name}" value="${value}">${before}<span>${label}</span></label>`;
  $("themes").innerHTML = Object.entries(THEMES).map(([id, name]) => radio("theme", id, name, planet(id))).join("");
  $("fonts").innerHTML = Object.entries(FONT_NAMES).map(([id, name]) => radio("font", id, name).replace("<label", `<label data-font="${id}"`)).join("");       // each name in its own letters
  $("ranges").innerHTML = Object.entries(SLIDERS).map(([key, { label, min, max, step }]) => `
    <div class="range"><label for="set-${key}">${label}</label><output for="set-${key}" aria-hidden="true"></output>
    <input type="range" id="set-${key}" name="${key}" min="${min}" max="${max}" step="${step}"></div>`).join("");

  function show(value) {
    const { data, variables } = look(value, still.matches);
    Object.assign(page.dataset, data);
    for (const [name, text] of Object.entries(variables)) page.style.setProperty(name, text);
    const picked = { ...value, font: fonts.includes(value.font) ? value.font : "system" };
    for (const input of panel.querySelectorAll("input[type=radio]")) input.checked = picked[input.name] === input.value;
    for (const [key, { min, max, show: words }] of Object.entries(SLIDERS)) {
      const input = $(`set-${key}`);
      input.value = value[key];
      input.previousElementSibling.value = words(value[key]);
      input.setAttribute("aria-valuetext", words(value[key]));
      input.style.setProperty("--progress", `${100 * (value[key] - min) / (max - min)}%`);
    }
    $("calm").setAttribute("aria-pressed", data.calm);
    $("still").checked = data.calm;
    $("calm").disabled = $("still").disabled = still.matches;
    $("calm-info").textContent = still.matches ? SAY.calmBySystem : SAY.calm;
  }
  settings.subscribe(show);
  still.addEventListener("change", () => show(settings.value));

  panel.addEventListener("input", ({ target }) => {
    if (target.name) settings.update({ [target.name]: target.type === "range" ? Number(target.value) : target.type === "checkbox" ? target.checked : target.value });
  });
  $("calm").addEventListener("click", () => settings.update({ calm: !settings.value.calm }));
  $("reset").addEventListener("click", () => {
    settings.update(Object.fromEntries(RESET.map((key) => [key, DEFAULT_SETTINGS[key]])));
    $("comfort-status").textContent = SAY.reset;
  });

  async function dictionary(ask) {
    const say = (message) => { $("comfort-status").textContent = message; };
    try {
      const words = await ask(await app.ready);
      say(words.length ? "" : SAY.noWords);
      $("words-list").replaceChildren(...words.map((word) => {
        const line = document.createElement("li");
        const remove = Object.assign(document.createElement("button"), { type: "button", className: "btn", textContent: "Retirer" });
        remove.setAttribute("aria-label", `Retirer « ${word} »`);
        remove.addEventListener("click", async () => {
          const at = [...$("words-list").children].indexOf(line);
          if (!await dictionary((bridge) => bridge.dictionary_remove(word))) return;
          say(SAY.removed(word));
          const rest = $("words-list").children;
          (rest[Math.min(at, rest.length - 1)]?.querySelector("button") ?? $("words-title")).focus();
        });
        line.append(word, remove);
        return line;
      }));
      return true;
    } catch {
      say(SAY.failed);
      return false;
    }
  }

  $("settings").addEventListener("click", () => {
    app.stopReading();
    dictionary((bridge) => bridge.dictionary_list());
    panel.showModal();
    panel.scrollTop = 0;
  });
  $("close").addEventListener("click", () => panel.close());

  loadable(document.fonts).then((found) => {
    fonts = found;
    for (const input of panel.querySelectorAll("input[name=font]")) input.parentElement.hidden = input.value !== "system" && !found.includes(input.value);
    show(settings.value);
  });
}
