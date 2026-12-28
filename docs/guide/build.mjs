// Prints the guide, the privacy page and the report for the client with the Edge of this computer: node docs/guide/build.mjs
// The pictures of img/ are taken from the real window by shots.py, not here.
import { execFile } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));
const client = join(here, "../Conception French Version Client");
const documents = [
  [join(here, "guide.html"), join(here, "Guide DYS-fr.pdf")],
  [join(here, "confidentialite.html"), join(here, "Confidentialité DYS-fr.pdf")],
  [join(client, "bilan-2.0.html"), join(client, "Bilan DYS-fr 2.0.pdf")],
];
const edge = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(existsSync);

async function print([html, pdf]) {
  const profile = mkdtempSync(join(tmpdir(), "dysfr-guide-"));
  rmSync(pdf, { force: true });
  await new Promise((done) => execFile(edge, ["--headless=new", "--disable-gpu", `--user-data-dir=${profile}`, "--no-pdf-header-footer",
    "--generate-pdf-document-outline", `--print-to-pdf=${pdf}`, pathToFileURL(html).href], { timeout: 60_000 }, done));
  rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  if (!existsSync(pdf)) throw new Error(`Edge did not write ${pdf}`);
  console.log(pdf, `${Math.round(statSync(pdf).size / 1024)} KB`);
}

await Promise.all(documents.map(print));
