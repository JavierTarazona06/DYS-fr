// Minou: how the cat is drawn, what it can wear and the city behind. Only strings of SVG, no DOM.
import { DEFAULT_SETTINGS } from "./contracts.js";
import { at, disc, line, oval, path, spark, svg } from "./drawing.js";

// The swatches only recolour Minou. They never enter the reading theme.
export const coats = {
  violet: { label:"Violet", base:"#2c0062", shade:"#210050", lit:"#4c149b", rim:"#ff7ad9", stripe:"#7024c7", ear:"#b65aff", bib:"#471189", brow:"#daa1ff" },
  blue:   { label:"Bleu",   base:"#102868", shade:"#111753", lit:"#2546ac", rim:"#79efff", stripe:"#376de0", ear:"#66afff", bib:"#223e8d", brow:"#a6eaff" },
  green:  { label:"Vert",   base:"#073b45", shade:"#092537", lit:"#075662", rim:"#80ffd2", stripe:"#088781", ear:"#22d2a9", bib:"#045259", brow:"#95ffe5" },
  ginger: { label:"Roux",   base:"#792339", shade:"#531438", lit:"#9e361d", rim:"#ffcf56", stripe:"#e65c20", ear:"#ff9650", bib:"#9b3341", brow:"#ffda96" }
};
const eyewear = {none:"Sans", round:"Rondes", square:"Carrées"};
const hats = {none:"Sans", beret:"Béret", magic:"Magicien"};
// src/dysfr/app/settings.py accepts these same names.
export const WARDROBE = { glasses: eyewear, hat: hats, coat: coats };

/**
 * What it wears: `{pet_glasses: "round", …}` of the settings becomes `{glasses: "round", …}`.
 * A name that nobody knows is the one of the first Minou.
 * @param {Partial<import("./contracts.js").Settings>} settings
 */
export function outfit(settings) {
  return Object.fromEntries(Object.entries(WARDROBE).map(([piece, choices]) => {
    const wanted = settings[`pet_${piece}`];
    return [piece, Object.hasOwn(choices, wanted) ? wanted : DEFAULT_SETTINGS[`pet_${piece}`]];
  }));
}

export function cloud(x, y, k, light, shade) {
  return at(x, y, k, line(shade, 12, "M28 17h94") + line(light, 19, "M0 10h96M22-1h43") + line(light, 7, "M113 9h17"));
}
export function halos(x, y, r, colors) {
  return colors.map((color,i) => disc(x, y, r * (1 - i * .65 / (colors.length - 1)), color)).join("");
}
function stars(x, y, k = 1) {
  return at(x, y, k, spark(0, 0, 11) + spark(116, 22, 6, "#ffb2fa") + spark(39, 93, 5, "#aef5ff") +
    disc(64, 34, 3, "#cb6dff") + disc(-16, 54, 4, "#ff7ad9") + disc(152, 74, 3, "#ffcf41"));
}

function glasses(kind) {
  if (kind === "none") return "";
  const round = kind === "round";
  const base = round ? "#28ddd9" : "#ffb918";
  const light = round ? "#99fff0" : "#ffec85";
  const lens = round ? "M-24 0a24 24 0 1 0 48 0a24 24 0 1 0-48 0"
    : "M-24-11Q-24-22-12-22H12Q24-22 24-11V9Q24 22 12 22H-12Q-24 22-24 9Z";
  const shine = round ? "M-24 0A24 24 0 0 1 8-22.6" : "M-24 0V-11Q-24-22-12-22H10";
  const frame = line(base, 7, lens) + line(light, 5, shine) +
    line("#fffde5", 4, round ? "M-18-9q2-5 8-8" : "M-17-10q0-5 6-5");
  return line(base, 6, "M-9-2Q-1-8 7-2M-57-6L-72-12M55-6L70-12") +
    at(-33,0,1,frame) + at(31,0,1,frame) +
    disc(-60,-7,4,"#ffe876") + disc(58,-7,4,"#ffe876");
}

function hat(kind) {
  if (kind === "beret") {
    return at(-5,-70,1,
      line("#ac155f",9,"M1-27Q-1-39 7-41") +
      path("#bc145f","M-40 6Q-75-3-47-21Q-11-44 39-21Q69-7 41 6Q12 13-40 6Z") +
      path("#fe4787","M-54-3Q-64-17-21-30Q14-38 44-18Q34 0-1 0Z") +
      path("#ff90be","M-48-13Q-31-32 4-30Q-18-27-23-18Z") +
      line("#8e125b",10,"M-39 6Q-3-2 37 6") + line("#ff659e",4,"M-39 3Q-14-2 4 0") +
      disc(29,-7,10,"#ffb825") + spark(29,-8,7,"#fff6b8"), -12);
  }
  if (kind === "magic") {
    return at(0,-68,.94,
      path("#4c25ae","M-43 1Q-32-53 6-63Q23-68 44-45Q19-46 26-31L41 4Z") +
      path("#4961f3","M-43 1Q-31-51 5-63Q16-65 27-58Q-2-58 4-25L14 0Z") +
      path("#9688ff","M-33-23Q-18-57 8-63Q-8-56-14-34Z") +
      path("#ffae14","M-39-15Q0-24 33-15L39-2H-42Z") +
      path("#ffdf53","M-39-15Q-22-19 6-19L10-6H-42Z") +
      line("#3622a4",13,"M-49 5Q-4-4 49 5") + line("#8371ff",7,"M-49 2Q-12-6 28-1") +
      spark(-7,-34,10,"#fffbb0") + disc(12,-44,3,"#ffd54c") + spark(43,-45,10,"#ffdf53") +
      disc(-22,-25,2.7,"#ffdf53"), -5);
  }
  return "";
}

function face(mood, fur, frames) {
  const iris = "#ffee57", nose = "#ff8edb";
  const think = mood === "thinking", ask = mood === "doubt", joy = mood === "done";
  const rest = mood === "listen";
  const brows = think ? "M-44-31q11-4 20 0M23-37q8-6 16-4"
    : ask ? "M-46-27l17-5M20-38q9-8 19-4"
    : joy ? "M-42-32q9-6 17-3M22-35q9-3 17 2"
    : "M-43-28q8-6 16-4M23-32q9-2 16 4";
  const eyes = joy ? line(iris, 8, "M-44 1q10-19 21-1M21 0q11-18 21 1")
    : rest ? line(iris, 7, "M-45-3q10 15 22 0M21-3q12 15 22 0")
    : at(think ? 4 : ask ? 3 : 0, think ? (frames === "none" ? -5 : -2) : 0, 1,
      oval(-33, -1, 10, 13, iris) + oval(31, -1, 10, ask ? 15 : 13, iris));
  const mouth = joy
    ? path("#260542","M-18 25Q0 30 18 25C16 50-16 50-18 25") +
      path("#ff689f","M-10 39Q0 29 10 39Q0 48-10 39")
    : ask ? oval(0, 32, 6, 7, "#ffa7ff")
    : think ? line("#ffd6ec", 5,"M-4 28q7 3 14-1")
    : line("#ffd6ec", 5, "M-18 23Q-10 36 0 23Q10 36 18 23");
  const snout = path(nose, "M-8 13Q-11 8-5 8H5Q11 8 8 13L3 18Q0 21-3 18Z");
  const y = frames === "none" ? 16 : 24;
  return oval(-50,y,13,7,"#ff76bf") + oval(49,y,13,7,"#ff76bf") +
    at(0,frames === "none" ? 0 : -7,1,line(fur.brow,7,brows)) +
    eyes + glasses(frames) + snout + mouth;
}
function pose(mood, tilt, head, kind) {
  const angle = { ready: tilt, thinking: -7, done: 4, doubt: 13, listen: -4 }[mood];
  const up = { ready: 0, thinking: -4, done: -8, doubt: 1, listen: 2 }[mood];
  const phones = mood !== "listen" ? "" :
    line("#ffbf02", 14, `M-86 7V-14Q-86 -103 0 -103T86-14V7`) +
    line("#fff0a0", 4, `M-86-27Q-77 -108 0 -108`) +
    line("#2f1aab", 31, "M-84-7v30M84-7v30") +
    line("#00ccff", 21, "M-91-6v27M91-6v27") + line("#aef5ff", 6, "M-96-4v12M87-4v12");
  return at(0, up, 1, head + phones + hat(kind), angle);
}
function gesture(mood, x) {
  if (mood === "thinking") return at(x, -94, 1,
    disc(-19, 34, 4, "#fff7e8") + disc(-12, 21, 8, "#fff7e8") + oval(3, -6, 34, 23, "#fff7e8") +
    [-12, 3, 18].map(i => disc(i, -6, 4.7, "#5813a9")).join(""));
  if (mood === "done") return spark(104, -61, 19, "#fff98c") + spark(119, -88, 9, "#fff7e8") + spark(-109, -49, 14, "#ff7ad9");
  if (mood === "doubt") return at(-115,-96,1,
    disc(1, 5, 26, "#ff9903") + disc(0, 0, 26, "#ffee40") +
    line("#2c0062", 6, "M-8-7C-6-18 10-16 8-7C7 0 0-2 0 4") + disc(0, 13, 3.5, "#2c0062"), -10);
  if (mood === "listen") return at(111,-82,1, line("#07ccbe",7,"M-10-4v8M0-14v28M10-8V8"),12);
  return "";
}
export function paw(x, y, base, shade, toe, angle = 0, k = 1) {
  return at(x, y, k, path(shade,"M-24 0Q-24-20-2-20Q23-20 23 1V5Q22 17-2 17Q-24 17-24 0") +
    path(base, "M-24 0Q-24-20-2-20Q16-20 17-4Q18 11-2 11Q-24 11-24 0") +
    line(toe, 3, "M-10 4l-1 6M1 4v7"), angle);
}

export function minou(mood, ledge, look) {
  const fur = coats[look.coat];
  const {base:plum, shade, lit, rim} = fur;
  const ears = "M-76-15Q-85-96-74-97Q-66-100-29-67Q-5-74 25-68Q66-105 74-97Q82-91 76-22C97 36 58 67-2 67C-62 67-97 32-76-15Z";
  const head = at(-4,-5,1,path(rim, ears)) + path(plum, ears) +
    path(lit,"M-75-18Q-81-75-75-95Q-68-101-29-67Q0-75 25-68Q58-97 70-98L52-56C-57-67-36 11-77 21Q-85 4-75-18") +
    path(fur.ear,"M-66-76Q-66-82-60-77L-40-57Q-59-51-65-41ZM63-77Q67-81 67-75L65-42Q56-55 40-57Z") +
    path(fur.stripe,"M-25-67Q-21-46-13-46L-10-70M-3-70Q-4-48 4-42L13-70M20-69L19-50Q26-51 34-65") +
    path(fur.bib,"M-72 31Q-55 24-37 25Q-1 35 25 23Q49 16 73 32Q53 67-2 67Q-51 67-72 31") +
    line(fur.ear, 4,"M-63 7l-30-5M-61 20l-29 8M63 7l23-4M61 20l24 7") +
    at(-2,1,1,face(mood, fur, look.glasses));
  const tail = "M26 114C126 133 98 52 130 14C157-24 137-50 117-37Q109-32 113-23";
  const curl = at(-4,-4,1,line(rim,26,tail)) + line(plum,26,tail) +
    line(fur.stripe,26,"M130 14Q146-10 141-24") + line(fur.ear,24,"M141-24C135-46 107-44 113-23");
  const body = ledge ? "M-39 39Q-56 67-56 88H73Q66 55 42 46Z" : "M-39 39C-63 77-86 145-32 146H47C116 146 86 55 42 46Z";
  const scarf = path("#01b3bd","M-48 47Q-2 61 48 45L48 69Q18 76-14 91Q-33 86-47 73Z") +
    path("#80e6d8","M-48 48Q24 62 48 48V61Q7 62-40 80Q-50 71-48 48") +
    disc(-9,78,14,"#ff9903") + disc(-11,76,13,"#ffd54c") + spark(-11,76,8,"#fff7e8");
  const feet = ledge ? 92 : 137;
  return at(0, ledge ? -21 : 0,.93,curl) +
    at(-4,-3,1,path(rim,body)) + path(shade,body) +
    path(plum,ledge ? "M-37 52Q-58 72-55 88H28L40 63Z" : "M-37 52Q-67 81-55 136H28L40 63Z") +
    (ledge ? "" : path(lit,"M53 88Q67 96 79 95L83 105Q63 105 53 88M54 110Q75 117 85 111L86 121Q61 124 54 110")) +
    scarf + pose(mood,-5,head,look.hat) +
    paw(-44,feet,lit,shade,fur.brow,-3) + paw(28,feet+1,lit,shade,fur.brow,6) +
    gesture(mood, 112);
}

export function town(x, y, scale, far, near, light) {
  function house(left, top, w, shade) {
    return at(left,top,w/60,
      path(shade,"M0 0L8 0V-24H16V-11L30-22L67 4H60V140H0V4H-7Z") +
      path(light,"M12 16h10v15H12ZM36 16h10v15H36ZM12 49h10v15H12Z"));
  }
  return at(x,y,scale,house(33,22,56,far)+house(89,9,65,far)+house(157,27,64,far)+house(6,40,52,near)+house(61,62,54,near)+house(118,48,57,near)+house(176,63,74,near));
}

export function tile(group, id) {
  if (id === "none") return svg("0 0 64 40",
    line("var(--soft)",3.2,"M47 20a15 15 0 1 1-30 0a15 15 0 1 1 30 0M22 30L42 10"));
  if (group === "glasses") return svg("0 0 64 40",
    line("#30116a",34,"M18 20h28") + at(32.4,20,.375,glasses(id)));
  if (group === "hat") return svg("0 0 64 40",
    at(32,id === "magic" ? 63 : 61, id === "magic" ? .45 : .5,hat(id)));
  const fur = coats[id];
  const ears = "M-19 0Q-21-19-17-17L-8-12Q0-14 8-12L17-17Q21-19 19 0C24 21-24 21-19 0Z";
  return svg("0 0 64 40",at(32,21,1,
    at(-1,-1.5,1,path(fur.rim,ears)) + path(fur.base, ears) +
    path(fur.stripe,"M-19 7Q-23-18-17-17L-8-12Q-15-9-19 7M-5-12L-2-5L1-13M3-12L5-6L8-12") +
    oval(-8,1,2.4,3.8,"#ffee57") + oval(8,1,2.4,3.8,"#ffee57") + path("#ff8edb","M-3 3H3L0 6Z")));
}

// The banner and portrait frame the same city at different aspect ratios.
export function cityscape(frame, theme) {
  if (theme === "contraste") return "";
  const dark = theme === "sombre", blue = theme === "clair";
  const circles = dark ? ["#460e91","#620fa2","#922ed3","#fff7a4"] :
    blue ? ["#aef5ff","#c7f4f5","#fffcd2","#ffee71"] : ["#ffe47a","#ffed93","#fffaaf","#fff7e8"];
  const roof = dark ? ["#602399","#4b1687","#ffd54c"] : blue ? ["#54c2cd","#2994ad","#ffed93"] : ["#ffbd36","#ff9903","#fff7b2"];
  const leftCloud = dark ? "#6c2aa6" : "#fff7e8", rightCloud = dark ? "#8a33be" : "#fff7e8";
  if (frame === "banner") {
    return halos(347,133,250,circles) +
      (dark ? stars(70,50) + stars(480,53) : "") +
      cloud(67,75,.9,leftCloud,circles[1]) + cloud(489,59,.85,rightCloud,circles[1]) +
      town(80,144,.58,...roof) + town(425,122,.86,...roof) +
      spark(190,56,10,dark?"#ffd54c":"#fff7e8") + spark(485,95,11);
  }
  const [ledge,edge,shadow] = dark ? ["#9360d9","#6836b8","#462284"] :
    blue ? ["#89e7ec","#53c3d4","#2c99b4"] : ["#ffdd6b","#ffbd43","#eb8128"];
  return halos(162,186,231,circles) +
    (dark ? stars(26,35,.9) + stars(273,15,.63) : "") +
    cloud(-8,103,.42,leftCloud,circles[1]) + cloud(258,118,.57,rightCloud,circles[1]) +
    town(-41,194,.68,...roof) + town(205,174,.77,...roof) +
    path(edge,"M0 278H320V320H0Z") + path(ledge,"M0 278H320V308H0Z") +
    oval(175,296,106,11,shadow);
}
