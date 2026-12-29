// Draws the pictures of the installer with the Edge of this computer: node packaging/v2/windows/art/make.mjs
// Minou, the city and the sparks are the ones of the application (ui/); what is only here is what Minou holds.
import { execFile } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { DEFAULT_SETTINGS } from "../../../../ui/contracts.js";
import { at, disc, line, oval, path, spark, svg } from "../../../../ui/drawing.js";
import { cloud, coats, halos, minou, outfit, paw, town } from "../../../../ui/minou.js";

const here = fileURLToPath(new URL(".", import.meta.url));
const edge = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
const SCALE = 2.5;                       // of Windows: above it, the installer enlarges them
const look = outfit(DEFAULT_SETTINGS), fur = coats[look.coat];

function pawMark(color) {
  return path(color, "M-13 9C-15 4-5-6 0-6S15 4 13 9Q11 14 4 12Q0 10-4 12Q-11 14-13 9") +
    oval(-14, -4, 3.8, 5, color) + oval(-5, -12, 4, 5.2, color) + oval(5, -12, 4, 5.2, color) + oval(14, -4, 3.8, 5, color);
}
const sticker = (x, y, color, angle = -12) => at(x, y, 1, disc(0, 2, 23, color) + disc(0, 0, 23, "#fff9e6") + pawMark(color), angle);

const pen = disc(28, 28, 27, "#ffd54c") + disc(27, 26, 25, "#ffee78") +
  at(25, 31, 1, path("#390979", "M-18 0L-7-6H14V6H-7Z") + path("#ff7ad9", "M13-6H18Q23-6 23 0Q23 6 18 6H13Z") +
    path("#4f62fc", "M-7-6H13V0H-7Z") + path("#ffbf81", "M-13-3L-7-6V6L-13 3Z") + path("#aef5ff", "M10-6H14V6H10Z"), -43) +
  spark(15, 17, 6, "#5813a9") + spark(40, 38, 5, "#5813a9");

const props = {
  parcel: path("#ff8c17", "M-94 79H83V196H-82Q-94 196-94 185Z") + path("#de4b32", "M83 79L132 56V172Q132 178 124 181L83 196Z") +
    path("#ffb324", "M-94 79H83V104H-94Z") + path("#ffe563", "M-29 82H2V125L-6 120L-12 126L-20 120L-29 126Z") +
    path("#f56a22", "M-94 79H83L54 124H-121Z") + path("#ffbd3c", "M-94 79H83L55 114H-117Q-125 114-119 106Z") +
    path("#ffe779", "M-94 79H83L78 85H-98Z") + path("#ffe27c", "M-25 79H6L-24 114H-55Z") +
    path("#ff9014", "M83 79L132 56L158 85Q162 90 155 94L113 113Z") + path("#ffd44e", "M83 79L132 56L137 62L88 86Z") +
    sticker(-47, 153, "#6a27b7") + path("#fff8d2", "M12 149H64V178H12Z") + line("#cb6930", 4, "M21 158h34M21 168h19") +
    line("#ffaf3e", 4, "M101 165v-18l-5 8M101 147l5 4M117 159v-18l-5 8M117 141l5 4"),
  folder: path("#b04c04", "M-105 187V68Q-105 54-91 54H-28L-7 77H95Q110 77 110 91V187Z") +
    at(0, 0, 1, path("#fff9dc", "M-82 74H83V178H-82Z") + line("#88ceda", 6, "M37 87h30M35 100h33"), -6) +
    path("#e97813", "M-105 91H110L92 185Q90 196 80 196H-82Q-93 196-94 185Z") +
    path("#ffb41b", "M-114 93Q-116 82-105 82H99Q111 82 109 93L94 173Q92 185 80 185H-85Q-96 185-98 173Z") +
    path("#ffdb48", "M-114 93Q-116 82-105 82H99Q111 82 109 93L106 104H-112Z") +
    sticker(48, 143, "#6215bf", 10) + line("#fff0a0", 6, "M-74 133h48M-72 147h25"),
  monitor: path("#482090", "M-27 158H27L35 188H-35Z") + line("#6937bd", 10, "M-54 191H54") +
    '<rect x="-107" y="71" width="214" height="105" rx="14" fill="#351372"/><rect x="-98" y="80" width="196" height="82" rx="7" fill="#81e9fc"/>' +
    path("#56bddd", "M-98 154Q-70 117-30 137Q30 155 42 122Q70 98 98 110V155Q98 162 91 162H-91Q-98 162-98 154Z") +
    disc(0, 169, 3, "#b9fffa") + at(-33, 88, 1.16, pen) + path("#3d147e", "M21 127L56 141L41 144L34 160Z"),
  suitcase: line("#2c146d", 12, "M-36 88V71Q-36 60-25 60H20Q31 60 31 71V88") +
    '<rect x="-100" y="78" width="218" height="118" rx="22" fill="#00648c"/><rect x="-106" y="78" width="203" height="118" rx="20" fill="#0ab4bd"/>' +
    path("#5ce4cf", "M-106 112V98Q-106 78-86 78H77Q97 78 97 98V112Z") + path("#382079", "M-76 78H-58V196H-76ZM51 78H69V196H51Z") +
    line("#ffca26", 11, "M-75 114H-59M51 114H69") + sticker(-20, 146, "#5d20c1", -16) +
    at(21, 124, .8, disc(0, 0, 18, "#ffb70d") + spark(0, 0, 14, "#fffbc8"), 14),
  book: path("#203096", "M-100 87Q-52 72 0 96Q52 72 100 87V180Q42 170 0 194Q-42 170-100 180Z") +
    path("#fffdf6", "M-94 72Q-44 66 0 87Q44 66 94 72V163Q49 156 0 178Q-49 156-94 163Z") +
    path("#dcdafa", "M0 87Q44 66 94 72V163Q49 156 0 178Z") + path("#4c56db", "M-96 89Q-44 81 0 101V187Q-58 163-96 172Z") +
    path("#606cfa", "M0 101Q44 81 96 89V172Q58 163 0 187Z") + path("#f67ac1", "M53 82L69 80V115L61 109L53 118Z") +
    spark(-47, 129, 20, "#ffe86c") + spark(-27, 113, 6, "#fffbe1"),
};

const wave = at(-73, 101, 1, line(fur.base, 36, "M30 9Q-14 3-32-53") + line(fur.lit, 15, "M-32-50Q-22-21-5-13") +
  at(-32, -58, 1, disc(0, 0, 25, fur.lit) + pawMark("#ff96de"), -25) + line("#ff7697", 6, "M-54-98l-8-13M-32-100v-19M-10-99l9-13"));

/** Minou behind something, with the paws over its edge. */
function holding(name) {
  const paws = (x, y, x2, y2, a, b) => paw(x, y, fur.lit, fur.shade, fur.brow, a) + paw(x2, y2, fur.lit, fur.shade, fur.brow, b);
  const cat = minou("ready", true, look).replace(paws(-44, 92, 28, 93, -3, 6), "");
  const back = name === "parcel" ? path("#ce492b", "M-94 79H84L133 56H-42Z") : "";
  return at(168, 196, 1, back + cat + props[name] + paws(-50, 83, 38, 84, -4, 6));
}
const sitting = (mood, more = "") => at(162, 226, 1.12, minou(mood, false, look) + more);

const rings = ["#ffe47a", "#ffed93", "#fffaaf", "#fff7e8"], roofs = ["#ffbd36", "#ff9903", "#fff7b2"];
const city = '<path fill="#ffd54c" d="M0 0H360V460H0Z"/>' + halos(176, 243, 210, rings) + cloud(-9, 113, .69, "#fff7e8", rings[1]) +
  cloud(302, 150, .54, "#fff7e8", rings[1]) + town(-57, 259, .91, ...roofs) + town(207, 239, 1.02, ...roofs) +
  path("#ffbd43", "M0 365H360V460H0Z") + path("#ffdd6b", "M0 365H360V415H0Z") + oval(174, 392, 146, 15, "#eb8128") +
  '<path d="M37 74C87 123 172 76 147 51C128 30 88 125 246 49" stroke="#da6d17" stroke-width="3.5" stroke-dasharray="6 10"/>' +
  at(272, 36, 1, path("#483291", "M-35-9L40-12L-17 20L-18 2Z") + path("#82e4ff", "M-35-9L40-12L-18 2Z") +
    path("#4695ee", "M-17 20L-9 7L40-12Z") + path("#fffdf6", "M-9 7L40-12L8 27Z"), -17) +
  spark(44, 196, 13, "#fffef2") + spark(308, 86, 8, "#fffef2") + spark(26, 214, 5, "#ff819a");

// White, one after another: look.iss gives them their colour and finds them by this order.
const icons = {
  right: "M3 12h17M13 5l7 7-7 7", left: "M21 12H4M11 5l-7 7 7 7", check: "M4 12l5 5L20 6",
  person: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M5 21v-2q0-5 7-5t7 5v2",
  group: "M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M2 21v-2q0-5 7-5t7 5v2M17 5a3 3 0 0 1 0 6M18 14q4 1 4 5v2",
  folder: "M2 7V5q0-1 2-1h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V7ZM2 10h20",
  disk: "M2 13l3-9h14l3 9M4 13h16q2 0 2 2v3q0 2-2 2H4q-2 0-2-2v-3q0-2 2-2M6 16.5h.5M10 16.5h.5",
  desktop: "M4 4h16q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V6q0-2 2-2M12 17v4M8 21h8",
  lock: "M7 10V7a5 5 0 0 1 10 0v3M5 10h14q1 0 1 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 1-2M12 14v3",
  enter: "M4 13v6q0 2 2 2h13q2 0 2-2v-6M12 3v12M7 10l5 5 5-5",
  remove: "M3 6h18M9 5V3h6v2M5 6l1 13q0 2 2 2h8q2 0 2-2l1-13M10 10v7M14 10v7",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7h.1",
};
const strip = Object.values(icons).map((d, i) => at(i * 24, 0, 1, line("#fff", 2, d))).join("");

const cat = (body) => [360, 460, 342, 437, body];
const pictures = {
  city: cat(city), logo: [56, 56, 51.2, 51.2, pen], icons: [24 * Object.keys(icons).length, 24, 38.4 * Object.keys(icons).length, 38.4, strip],
  parcel: cat(holding("parcel")), folder: cat(holding("folder")), monitor: cat(holding("monitor")),
  book: cat(holding("book")), suitcase: cat(holding("suitcase")), working: cat(sitting("thinking")),
  ready: cat(sitting("done", wave + spark(82, -122, 10, "#fd4a99") + spark(-83, -121, 13, "#fffdf5"))), bye: cat(sitting("ready", wave)),
};

async function draw([name, [vw, vh, w, h, body]]) {
  const profile = mkdtempSync(join(tmpdir(), "dysfr-art-")), html = join(profile, "page.html"), png = join(here, `${name}.png`);
  writeFileSync(html, `<!doctype html><meta charset="utf-8"><style>body{margin:0}svg{display:block;width:${w * SCALE}px;height:${h * SCALE}px}</style>` +
    svg(`0 0 ${vw} ${vh}`, body, "", "none"));
  rmSync(png, { force: true });
  await new Promise((done) => execFile(edge, ["--headless=new", "--disable-gpu", `--user-data-dir=${profile}`, "--hide-scrollbars", "--force-device-scale-factor=1",
    "--default-background-color=00000000", `--window-size=${Math.round(w * SCALE)},${Math.round(h * SCALE)}`, `--screenshot=${png}`, pathToFileURL(html).href], { timeout: 60_000 }, done));
  rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  if (!existsSync(png)) throw new Error(`Edge did not draw ${png}`);
  console.log(name, `${Math.round(statSync(png).size / 1024)} KB`);
}

await Promise.all(Object.entries(pictures).map(draw));
