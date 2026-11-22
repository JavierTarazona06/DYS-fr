// The settings panel: colours, font, sizes, how much to correct, and the personal dictionary.
// It only writes variables on <html>: the text, the corrections and the decisions never pass through here.
import { DEFAULT_SETTINGS } from "./contracts.js";

/** @typedef {import("./contracts.js").Settings} Settings */

export const FONTS = { lexend: "DYS Lexend", atkinson: "DYS Atkinson", opendyslexic: "DYS OpenDyslexic" };
const percent = (value) => `${Math.round(value * 100)} %`;
// src/dysfr/app/settings.py has these same ends.
export const SLIDERS = {
  font_size: { label: "Taille du texte", min: 14, max: 40, step: 1, show: String },
  line_height: { label: "Espace entre les lignes", min: 1.2, max: 3, step: 0.1, show: (value) => value.toFixed(1).replace(".", ",") },
  letter_spacing: { label: "Espace entre les lettres", min: 0, max: 0.3, step: 0.01, show: percent },
  word_spacing: { label: "Espace entre les mots", min: 0, max: 0.8, step: 0.04, show: percent },
};
const RESET = ["theme", "font", "level", ...Object.keys(SLIDERS)];
const SAY = {
  level: "Ce réglage servira à la prochaine correction.",
  reset: "Les réglages de départ sont remis.",
  removed: (word) => `« ${word} » n’est plus dans votre dictionnaire.`,
  failed: "Le dictionnaire ne répond pas. Fermez les réglages, puis ouvrez-les de nouveau.",
};

/** What the page wears for some settings. @param {Settings} settings */
export function look({ theme, font, font_size, line_height, letter_spacing, word_spacing }) {
  return {
    data: { theme, font },
    variables: { "--size": `${font_size}px`, "--leading": `${line_height}`, "--letters": `${letter_spacing}em`, "--words": `${word_spacing}em` },
  };
}

/** The reading fonts whose files are there: one that is missing is not offered. */
export async function loadable(fonts) {
  const loads = Object.entries(FONTS).map(([id, family]) => fonts.load(`20px "${family}"`).then((faces) => faces.length > 0 && id, () => false));
  return (await Promise.all(loads)).filter(Boolean);
}

const radio = (name, value, label, more = "") => `<label data-${name}="${value}"><input type="radio" name="${name}" value="${value}"><span>${label}${more && `<small>${more}</small>`}</span></label>`;
const PANEL = `
  <div class="top"><h2 id="comfort-title">Réglages</h2><button type="button" popovertarget="comfort" popovertargetaction="hide">Fermer</button></div>
  <fieldset><legend>Couleurs</legend><div class="pick">
    ${radio("theme", "creme", "Crème")}${radio("theme", "clair", "Clair")}${radio("theme", "sombre", "Sombre")}${radio("theme", "contraste", "Contraste fort")}
  </div></fieldset>
  <fieldset id="fonts" hidden><legend>Police</legend><div class="pick">
    ${radio("font", "lexend", "Lexend")}${radio("font", "atkinson", "Atkinson")}${radio("font", "opendyslexic", "OpenDyslexic")}${radio("font", "system", "Verdana")}
  </div></fieldset>
  <section aria-label="Taille et espaces">${Object.entries(SLIDERS).map(([key, { label, min, max, step }]) => `
    <div class="slide"><label for="set-${key}">${label}</label><output for="set-${key}" aria-hidden="true"></output>
    <input type="range" id="set-${key}" name="${key}" min="${min}" max="${max}" step="${step}"></div>`).join("")}
  </section>
  <fieldset><legend>Corrections</legend><div class="pick wide">
    ${radio("level", "equilibre", "Équilibré", "Corrige aussi les accords et les mots qui se ressemblent.")}
    ${radio("level", "fidele", "Fidèle", "Corrige seulement les mots qui n’existent pas. Pour les autres, c’est vous qui choisissez.")}
  </div></fieldset>
  <section aria-labelledby="words-title"><h3 id="words-title" tabindex="-1">Mon dictionnaire</h3>
    <p id="words-empty" class="hint">Vide. Pour y mettre un mot, cliquez dessus dans le texte corrigé, puis sur « Ne plus jamais corriger ».</p>
    <ul id="words-list" aria-labelledby="words-title"></ul>
  </section>
  <p><button type="button" id="reset">Remettre les réglages de départ</button></p>`;

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { settings, elements: { toolbar } } = app;
  const page = document.documentElement;
  const open = Object.assign(document.createElement("button"), { type: "button", id: "settings", textContent: "Réglages" });
  const panel = Object.assign(document.createElement("div"), { id: "comfort", popover: "auto", innerHTML: PANEL });
  panel.setAttribute("role", "region");
  panel.setAttribute("aria-labelledby", "comfort-title");
  open.setAttribute("popovertarget", "comfort");
  toolbar.append(open);
  toolbar.after(panel);       // right after its button, for the Tab key

  const $ = (id) => panel.querySelector(`#${id}`);
  let fonts = [];

  settings.subscribe((value) => {
    const { data, variables } = look(value);
    Object.assign(page.dataset, data);
    for (const [name, text] of Object.entries(variables)) page.style.setProperty(name, text);
    show(value);
  });

  function show(value) {
    const picked = { ...value, font: fonts.includes(value.font) ? value.font : "system" };
    for (const input of panel.querySelectorAll("input[type=radio]")) input.checked = picked[input.name] === input.value;
    for (const [key, slider] of Object.entries(SLIDERS)) {
      const input = $(`set-${key}`);
      input.value = value[key];
      input.previousElementSibling.value = slider.show(value[key]);
      input.setAttribute("aria-valuetext", slider.show(value[key]));
    }
  }

  panel.addEventListener("input", ({ target }) => {
    settings.update({ [target.name]: target.type === "range" ? Number(target.value) : target.value });
    if (target.name === "level") app.say(SAY.level);
  });
  $("reset").addEventListener("click", () => {
    settings.update(Object.fromEntries(RESET.map((key) => [key, DEFAULT_SETTINGS[key]])));
    app.say(SAY.reset);
  });

  async function dictionary(ask) {
    try {
      const words = await ask(await app.ready);
      $("words-empty").hidden = words.length > 0;
      $("words-list").replaceChildren(...words.map((word) => {
        const line = document.createElement("li");
        const remove = Object.assign(document.createElement("button"), { type: "button", className: "quiet", textContent: "Enlever" });
        remove.setAttribute("aria-label", `Enlever ${word}`);
        remove.addEventListener("click", async () => {
          const at = [...$("words-list").children].indexOf(line);
          if (!await dictionary((bridge) => bridge.dictionary_remove(word))) return;
          app.say(SAY.removed(word));
          const rest = $("words-list").children;
          (rest[Math.min(at, rest.length - 1)]?.querySelector("button") ?? $("words-title")).focus();
        });
        line.append(word, remove);
        return line;
      }));
      return true;
    } catch {
      app.say(SAY.failed);
      return false;
    }
  }
  panel.addEventListener("beforetoggle", ({ newState }) => {
    if (newState === "open") dictionary((bridge) => bridge.dictionary_list());
  });

  // Whoever leaves with Tab must see where the focus is, and the panel covers the page.
  document.addEventListener("focusin", ({ target }) => {
    if (target !== open && !panel.contains(target) && panel.matches(":popover-open")) panel.hidePopover();
  });

  loadable(document.fonts).then((found) => {
    fonts = found;
    $("fonts").hidden = !found.length;
    for (const input of panel.querySelectorAll("input[name=font]")) input.parentElement.hidden = input.value !== "system" && !found.includes(input.value);
    show(settings.value);
  });
}
