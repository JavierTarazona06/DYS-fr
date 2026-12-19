// « Écouter »: reads the corrected text aloud with a voice of Windows. It works without a connection.
import { icon } from "./drawing.js";

const SAY = {
  noVoice: "Aucune voix française n’est installée. Pour en ajouter une dans Windows : Paramètres, « Heure et langue », « Voix », puis « Ajouter des voix ».",
  failed: "La lecture à voix haute n’a pas marché. Appuie de nouveau sur « Écouter ».",
};
const RATE = 0.9;                 // a little slower than normal: easier to follow with the eyes
const VOICES_WAIT_MS = 2000;      // the list of voices arrives some time after the page
const LONGEST = 220;              // writing without full stops is common; short pieces also stop at once

/**
 * Only voices that live on this computer: an online voice would send the text to a server.
 * @param {SpeechSynthesisVoice[]} voices
 */
export function chooseVoice(voices) {
  const local = voices.filter((voice) => voice.localService && /^fr\b/i.test(voice.lang.replace("_", "-")));
  const rank = (voice) => (/^fr.FR$/i.test(voice.lang) ? 0 : 2) + (voice.default ? 0 : 1);
  return local.sort((a, b) => rank(a) - rank(b))[0] ?? null;
}

/** Sentences, and pieces of the very long ones, cut at a comma or a space. */
export function pieces(text) {
  const out = [];
  for (const { segment } of new Intl.Segmenter("fr", { granularity: "sentence" }).segment(text)) {
    let rest = segment.trim();
    while (rest.length > LONGEST) {
      const head = rest.slice(0, LONGEST);
      const comma = Math.max(head.lastIndexOf(", "), head.lastIndexOf("; "), head.lastIndexOf(": "));
      const cut = comma > LONGEST / 3 ? comma + 1 : head.lastIndexOf(" ") > 0 ? head.lastIndexOf(" ") : LONGEST;
      out.push(rest.slice(0, cut).trim());
      rest = rest.slice(cut).trim();
    }
    if (/[\p{L}\p{N}]/u.test(rest)) out.push(rest);
  }
  return out;
}

/**
 * @param {SpeechSynthesis|undefined} synth
 * @param {(text: string) => SpeechSynthesisUtterance} makeUtterance
 * @param {{onState?: (reading: boolean) => void, onProblem?: (message: string) => void, wait?: number}} options
 */
export function createReader(synth, makeUtterance, { onState = () => {}, onProblem = () => {}, wait = VOICES_WAIT_MS } = {}) {
  let turn = 0;                   // what an old reading says after a stop is ignored
  let reading = false;
  let current = null;             // without a reference the browser may drop it and never tell the end

  const set = (value) => { if (reading !== value) onState(reading = value); };

  function voices() {
    if (!synth) return Promise.resolve([]);
    if (synth.getVoices().length) return Promise.resolve(synth.getVoices());
    return new Promise((resolve) => {
      const done = () => {
        clearTimeout(timer);
        synth.removeEventListener("voiceschanged", done);
        resolve(synth.getVoices());
      };
      const timer = setTimeout(done, wait);
      synth.addEventListener("voiceschanged", done);
    });
  }

  function stop() {
    turn += 1;
    current = null;
    synth?.cancel();
    set(false);
  }

  async function read(text) {
    stop();
    const mine = turn;
    const queue = pieces(text);
    if (!queue.length) return;
    set(true);
    const voice = chooseVoice(await voices());
    if (mine !== turn) return;
    if (!voice) {
      set(false);
      onProblem(SAY.noVoice);
      return;
    }
    const next = () => {
      if (mine !== turn) return;
      if (!queue.length) {
        current = null;
        set(false);
        return;
      }
      current = makeUtterance(queue.shift());
      Object.assign(current, { voice, lang: voice.lang, rate: RATE });
      current.onend = next;
      current.onerror = () => {
        if (mine !== turn) return;
        stop();
        onProblem(SAY.failed);
      };
      synth.speak(current);
    };
    next();
  }

  return { read, stop, get reading() { return reading; } };
}

/** @param {ReturnType<typeof import("./app.js").start>} app */
export function mount(app, view = globalThis) {
  const { session, elements: { listen: button } } = app;
  const root = button.ownerDocument;

  const reader = createReader(view.speechSynthesis, (text) => new view.SpeechSynthesisUtterance(text), {
    onState: (reading) => {
      button.innerHTML = reading ? `${icon("stop")}Arrêter` : `${icon("listen")}Écouter`;
      button.classList.toggle("playing", reading);
      app.minou.set({ listening: reading });
    },
    onProblem: (message) => app.say(message),
  });
  app.stopReading = reader.stop;
  button.addEventListener("click", () => (reader.reading ? reader.stop() : reader.read(session.resultText())));
  session.subscribe(() => {
    button.disabled = !session.shown;
    if (reader.reading && session.phase === "correcting") reader.stop();     // a new text is on its way
  });
  root.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && reader.reading) reader.stop();
  });
  view.addEventListener?.("pagehide", () => reader.stop());                  // the voice outlives the page otherwise
}
