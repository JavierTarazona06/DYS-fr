import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createFakeBridge } from "../../../ui/bridge.fake.js";
import { createSession, findChange, follow, overlaps } from "../../../ui/session.js";

const edit = (text, original, replacement, extra = {}) => {
  const start = text.indexOf(original);
  const end = start + original.length;
  return { id: `${start}:${end}:${replacement}`, start, end, original, replacement, kind: "ortografia", source: "t",
    confidence: 1, alternatives: [], reason: "", explanation: "", ...extra };
};
const answer = (request, applied, { doubtful = [], stage = "base", span = null, status = "corrected" } = {}) => ({
  request_id: request.request_id, revision: request.revision, stage, status, original: request.text,
  applied, doubtful, refused_count: 0, replaced_span: span, timings_ms: {},
});
function corrected(text, applied, doubtful = []) {
  const session = createSession();
  session.setText(text);
  const request = session.begin();
  assert.ok(session.receive(answer(request, applied, { doubtful })));
  return { session, request, item: (word) => session.shown.items.find((i) => i.edit.original === word) };
}

test("the six fixtures end in the text that the contract expects", () => {
  for (const name of ["01-simple", "02-emoji-utf16", "03-gap", "04-engine-failure", "05-partial", "06-advanced-progressive"]) {
    const { request, wire_events, rendered } = JSON.parse(readFileSync(new URL(`../../../contracts/fixtures/${name}.json`, import.meta.url), "utf8"));
    const session = createSession();
    session.setText(request.text);
    const own = session.begin();
    const texts = [];
    for (const event of wire_events) {
      if (event.type !== "result") continue;
      assert.ok(session.receive({ ...event.result, request_id: own.request_id, revision: own.revision }), name);
      texts.push(session.shown ? session.resultText() : session.text);
      assert.equal(session.segments().map((s) => s.text ?? s.current).join(""), session.resultText(), name);
    }
    assert.deepEqual(texts, rendered, name);
  }
});

test("an advanced sentence replaces the base edits of that sentence only", () => {
  const text = "Une pome. Il fait bau.";
  const { session, request } = corrected(text, [edit(text, "pome", "pomme"), edit(text, "bau", "bal")]);
  session.receive(answer(request, [edit(text, "bau", "beau")], { stage: "advanced", span: [10, 22] }));
  assert.equal(session.resultText(), "Une pomme. Il fait beau.");
});

test("a decided word is frozen, even against an edit with other limits or another word", () => {
  const text = "Il fait bau temp.";
  const { session, request, item } = corrected(text, [edit(text, "bau", "bal"), edit(text, "temp", "temps")]);
  session.decide(item("bau"), null);
  assert.equal(session.resultText(), "Il fait bau temps.");
  session.receive(answer(request, [edit(text, "fait bau", "faisait beau"), edit(text, "temp", "temps")],
    { stage: "advanced", span: [0, text.length] }));
  assert.equal(session.resultText(), "Il fait bau temps.");
  session.decide(item("bau"), "beau");
  session.receive(answer(request, [edit(text, "bau", "bas")], { stage: "advanced", span: [0, text.length] }));
  assert.equal(session.resultText(), "Il fait beau temp.");
});

test("answers to an old text or to another request are ignored and nothing changes", () => {
  const text = "Une pome.";
  const { session, request } = corrected(text, [edit(text, "pome", "pomme")]);
  assert.equal(session.setText("Une pome rouje."), request.request_id);
  assert.equal(session.receive(answer(request, [edit(text, "pome", "paume")], { stage: "advanced", span: [0, 9] })), false);
  const next = session.begin();
  assert.equal(session.receive({ ...answer(next, []), request_id: "r99" }), false);
  assert.equal(session.receive({ ...answer(next, []), revision: 1 }), false);
  assert.equal(session.resultText(), "Une pomme.");
  assert.ok(session.stale);
});

test("writing while it corrects leaves the text alone and asks for a new correction", () => {
  const session = createSession();
  session.setText("Une pome.");
  const request = session.begin();
  session.setText("Une pome rouge.");
  assert.equal(session.phase, "idle");
  assert.equal(session.receive(answer(request, [])), false);
  assert.equal(session.text, "Une pome rouge.");
});

test("decisions survive a new correction, wherever their word has moved", () => {
  const text = "Naël mange une pome. Il est contant.";
  const { session, item } = corrected(text, [edit(text, "pome", "pomme"), edit(text, "contant", "content")], [edit(text, "Naël", "Noël")]);
  session.decide(item("Naël"), null);
  session.decide(item("contant"), "comptant");
  let now = text;
  for (const step of ["Hier, Naël mange une pome. Il est contant.", "Hier, Naël mange deux pome. Il est contant.", "Hier, Naël mange deux pome. Il est contant. Voila"]) {
    session.setText(now = step);
  }
  const request = session.begin();
  session.receive(answer(request, [edit(now, "pome", "pommes"), edit(now, "contant", "content"), edit(now, "Voila", "Voilà")], { doubtful: [edit(now, "Naël", "Noël")] }));
  assert.equal(session.resultText(), "Hier, Naël mange deux pommes. Il est comptant. Voilà");
  assert.deepEqual(session.counts(), { corrected: 3, open: 0 });
});

test("a decision is forgotten when the person rewrites that word", () => {
  const text = "Il fait bau.";
  const { session, item } = corrected(text, [edit(text, "bau", "beau")]);
  session.decide(item("bau"), null);
  session.setText("Il fait baux.");
  const request = session.begin();
  session.receive(answer(request, [edit("Il fait baux.", "baux", "beaux")]));
  assert.equal(session.resultText(), "Il fait beaux.");
});

test("a failure keeps the text and the previous correction", () => {
  const text = "Une pome.";
  const { session } = corrected(text, [edit(text, "pome", "pomme")]);
  session.receive(answer(session.begin(), [], { status: "failed" }));
  assert.equal(session.phase, "failed");
  assert.equal(session.resultText(), "Une pomme.");
  assert.equal(session.text, text);
});

test("a doubt changes nothing until somebody chooses", () => {
  const text = "Je mange du poisson.";
  const { session, item } = corrected(text, [], [edit(text, "poisson", "poison")]);
  assert.equal(session.resultText(), text);
  assert.deepEqual(session.counts(), { corrected: 0, open: 1 });
  session.decide(item("poisson"), "poison");
  assert.equal(session.resultText(), "Je mange du poison.");
  session.decide(item("poisson"), "poisson");
  assert.equal(item("poisson").choice, null);
  assert.deepEqual(session.counts(), { corrected: 0, open: 0 });
});

test("another text starts from nothing: no correction, no decision, no late answer", () => {
  const { session, item } = corrected("Je sui la", [edit("Je sui la", "sui", "suis")]);
  session.decide(item("sui"), null);
  const late = session.begin();
  const seen = [];
  session.subscribe((what) => seen.push([what, session.shown]));
  session.clear();
  assert.deepEqual([session.shown, session.phase, session.stale, session.resultText(), session.counts()], [null, "idle", false, "", { corrected: 0, open: 0 }]);
  assert.deepEqual(seen, [["result", null]]);
  assert.equal(session.receive(answer(late, [])), false);
});

test("nothing to correct in an empty text", () => {
  const session = createSession();
  session.setText("  \n");
  assert.equal(session.begin(), null);
});

test("spans: overlap, one change, and following a word", () => {
  assert.ok(overlaps({ start: 1, end: 3 }, { start: 2, end: 5 }));
  assert.ok(overlaps({ start: 2, end: 2 }, { start: 2, end: 2 }));
  assert.ok(!overlaps({ start: 1, end: 3 }, { start: 3, end: 5 }));
  assert.deepEqual(findChange("aab", "aaab"), { from: 2, to: 2, shift: 1 });
  const moves = (before, after, word) => {
    const start = before.indexOf(word);
    const at = follow({ start, end: start + word.length }, findChange(before, after), after);
    return at && after.slice(at.start, at.end);
  };
  assert.equal(moves("un mot ici", "un petit mot ici", "mot"), "mot");
  assert.equal(moves("un mot ici", "un mots ici", "mot"), null);
  assert.equal(moves("un mot ici", "un mot, ici", "mot"), "mot");
  assert.equal(moves("un mot ici", "un mt ici", "mot"), null);
  assert.equal(moves("👋 mot", "👋👋 mot", "mot"), "mot");
});

test("random writing never moves a decision onto other letters", () => {
  let seed = 7;
  const random = (n) => (seed = (seed * 48271) % 2147483647) % n;
  for (let round = 0; round < 300; round += 1) {
    let text = "le chat bau dort 👋 ici, bau et là";
    const session = createSession();
    session.setText(text);
    session.receive(answer(session.begin(), [edit(text, "bau", "beau")]));
    session.decide(session.shown.items[0], null);
    for (let step = 0; step < 12; step += 1) {
      const from = random(text.length + 1);
      const to = Math.min(text.length, from + random(4));
      text = text.slice(0, from) + ["", "x", " ", "bau", "é👋"][random(5)] + text.slice(to);
      session.setText(text);
      const { at } = session.shown.items[0];
      if (at) assert.equal(text.slice(at.start, at.end), "bau");
    }
    assert.equal(session.resultText(), "le chat bau dort 👋 ici, bau et là");
  }
});

test("against the fake bridge, from the click to the improved sentence", async () => {
  const bridge = createFakeBridge({ delayMs: 1, advancedDelayMs: 1 });
  const session = createSession();
  session.setText("👋 Je sui contant. Il fait bau.");
  const texts = [];
  await new Promise((resolve) => {
    bridge.onEvent((event) => {
      if (event.type === "result" && session.receive(event.result)) texts.push(session.resultText());
      if (texts.length === 3) resolve();
    });
    bridge.correct({ ...session.begin(), level: "equilibre" });
  });
  assert.deepEqual([texts[0], texts[2]], ["👋 Je suis content. Il fait bal.", "👋 Je suis content. Il fait beau."]);
});
