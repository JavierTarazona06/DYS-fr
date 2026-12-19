// « Mon Minou »: try things on, and keep them or not. What is kept goes with the other settings.
import { svg, at } from "./drawing.js";
import { DEFAULT_SETTINGS } from "./contracts.js";
import { cityscape, minou, outfit, tile, WARDROBE } from "./minou.js";

const POSES = [["ready", "Prêt"], ["thinking", "Je réfléchis…"], ["done", "Corrigé !"], ["doubt", "Un doute ?"], ["listen", "J’écoute"]];
const SAY = {
  first: "Minou a retrouvé son pelage violet et ses lunettes rondes, sans chapeau.",
  kept: "Ton Minou est gardé.",
};

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { settings } = app;
  const $ = (id) => document.getElementById(id);
  const dialog = $("wardrobe");
  let pose = 0;
  let trial = outfit(DEFAULT_SETTINGS);

  function preview() {
    const [mood, name] = POSES[pose];
    const city = `<g class="scenery">${cityscape("portrait", settings.value.theme)}</g>`;
    $("portrait").innerHTML = svg("0 0 320 320", city + at(151, 158, .94, minou(mood, false, trial)));
    $("pose-name").textContent = name;
  }

  function wear(look) {
    trial = { ...look };
    for (const radio of dialog.querySelectorAll("input")) radio.checked = trial[radio.name] === radio.value;
    preview();
  }

  for (const [piece, choices] of Object.entries(WARDROBE)) {
    $(piece).innerHTML = Object.entries(choices).map(([id, choice]) => (
      `<label><input type="radio" name="${piece}" value="${id}">${tile(piece, id)}<span>${choice.label ?? choice}</span></label>`)).join("");
  }

  $("customize").addEventListener("click", () => {
    app.stopReading();
    pose = 0;
    wear(outfit(settings.value));
    $("look-status").textContent = "";
    dialog.showModal();
    dialog.scrollTop = 0;
  });
  dialog.addEventListener("change", ({ target }) => {
    trial[target.name] = target.value;
    preview();
  });
  $("pose").addEventListener("click", () => {
    pose = (pose + 1) % POSES.length;
    preview();
  });
  $("reset-look").addEventListener("click", () => {
    wear(outfit(DEFAULT_SETTINGS));
    $("look-status").textContent = SAY.first;
  });
  $("cancel-look").addEventListener("click", () => dialog.close());
  $("save-look").addEventListener("click", () => {
    dialog.close();
    settings.update(Object.fromEntries(Object.entries(trial).map(([piece, id]) => [`pet_${piece}`, id])), 0);
    app.say(SAY.kept, false);
  });
}
