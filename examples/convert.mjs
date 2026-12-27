// Turn shipping labels into ZPL from Node.js 20 or newer. Nothing to install.
//   export RAPIDAPI_KEY=YOUR_KEY
//   node convert.mjs ../sample/letter-page.pdf
import { readFile, writeFile } from "node:fs/promises";
import { basename, extname } from "node:path";

const HOST = "shipping-label-pdf-to-zpl-barcode-checked.p.rapidapi.com";
const file = process.argv[2];
if (!file || !process.env.RAPIDAPI_KEY) {
  console.error("Usage: RAPIDAPI_KEY=YOUR_KEY node convert.mjs label.pdf");
  process.exit(2);
}

const form = new FormData();
form.append("file", new Blob([await readFile(file)]), basename(file));

const answer = await fetch(`https://${HOST}/v1/convert?dpi=203&preview=false`, {
  method: "POST",
  headers: { "X-RapidAPI-Key": process.env.RAPIDAPI_KEY, "X-RapidAPI-Host": HOST },
  body: form,
});
if (!answer.ok) {
  console.error(`Error ${answer.status}: ${await answer.text()}`);
  process.exit(2);
}

const { labels } = await answer.json();
for (const [i, label] of labels.entries()) {
  const out = `${basename(file, extname(file))}-${i + 1}.zpl`;
  if (!label.all_barcodes_matched || label.barcodes.length === 0) {
    console.error(`${out} not saved, check this label by eye:`, label.warnings);
    process.exitCode = 1;
    continue;
  }
  await writeFile(out, label.zpl);
  console.log(`Saved ${out}:`, label.barcodes.map((b) => `${b.type} ${b.data}`).join(", "));
}
