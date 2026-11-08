// Prints guide.html as « Guide DYS-fr.pdf » with the Edge of this computer: node docs/guide/build.mjs
// The pictures of img/ are taken from the real window by shots.py, not here.
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));
const edge = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(existsSync);
const out = join(here, "Guide DYS-fr.pdf");
const profile = mkdtempSync(join(tmpdir(), "dysfr-guide-"));
rmSync(out, { force: true });
spawnSync(edge, ["--headless=new", "--disable-gpu", `--user-data-dir=${profile}`, "--no-pdf-header-footer", "--generate-pdf-document-outline",
  `--print-to-pdf=${out}`, pathToFileURL(join(here, "guide.html")).href], { timeout: 60_000 });
rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
if (!existsSync(out)) throw new Error("Edge did not write the PDF");
console.log(out, `${Math.round(statSync(out).size / 1024)} KB`);
