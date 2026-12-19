// Minou over the page: the face it makes and what it says, from what is going on.
import { svg } from "./drawing.js";
import { cityscape, minou, outfit } from "./minou.js";

/** @typedef {"ready"|"thinking"|"done"|"doubt"|"listen"} Mood */

/**
 * @param {{engine: string, phase: string, text: boolean, shown: boolean, stale: boolean, marks: number, open: number, asking: boolean, listening: boolean}} now
 * @returns {[Mood, string, string]} the face, the title and the sentence
 */
export function scene({ engine, phase, text, shown, stale, marks, open, asking, listening }) {
  if (engine === "failed") return ["doubt", "Oh, un souci…", "Le correcteur ne démarre pas. Ferme DYS-fr, puis ouvre-le de nouveau."];
  if (asking) return ["doubt", "Un doute ?", "Tu peux toujours garder ton mot."];
  if (listening) return ["listen", "À l’écoute…", "Je lis ton texte à voix haute."];
  if (phase === "correcting") return ["thinking", "Minou réfléchit…", "Tu gardes toujours le dernier mot."];
  if (phase === "failed") return ["doubt", "Oh, un souci…", "Je n’ai pas pu relire. Ton texte n’a pas changé."];
  if (!shown) {
    return text ? ["ready", "À ton rythme !", "Quand tu veux, appuie sur « Corriger »."]
      : ["ready", "On écrit ensemble ?", "Moi, c’est Minou. Tu peux commencer par une petite phrase."];
  }
  if (stale) return ["ready", "Ton texte a changé !", "Appuie sur « Corriger » pour que je le relise."];
  if (open) return ["ready", "On relit ensemble ?", "Choisis un mot souligné pour voir sa fiche."];
  if (marks) return ["done", "Ton texte est prêt !", "Tu peux encore changer un mot en le touchant."];
  return ["done", "À toi de relire !", "Je n’ai trouvé aucune erreur. Tu peux copier ton texte ou l’écouter."];
}

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app) {
  const { session, settings } = app;
  const $ = (id) => document.getElementById(id);
  const now = { engine: "starting", asking: false, listening: false };
  const drawn = {};

  /** Only what changed: the cat nods each time it is drawn again. */
  function put(id, key, draw) {
    if (drawn[id] === key) return;
    drawn[id] = key;
    $(id).innerHTML = draw();
  }

  function show() {
    const { shown, phase, stale, text } = session;
    const [mood, title, words] = scene({
      ...now, phase, stale, text: !!text.trim(), shown: !!shown, marks: shown?.items.length ?? 0, open: session.counts().open });
    if ($("greet").textContent !== title) $("greet").textContent = title;
    if ($("message").textContent !== words) $("message").textContent = words;
    const look = outfit(settings.value);
    const { theme } = settings.value;
    put("dawn", theme, () => svg("0 0 640 200", cityscape("banner", theme), "", "xMidYMax meet"));
    put("mascot", `${mood} ${Object.values(look)}`, () => svg("-161 -153 322 270", minou(mood, true, look)));
  }

  app.minou = {
    /** @param {Partial<typeof now>} patch */
    set(patch) {
      Object.assign(now, patch);
      show();
    },
  };
  session.subscribe(show);
  settings.subscribe(show);
}
