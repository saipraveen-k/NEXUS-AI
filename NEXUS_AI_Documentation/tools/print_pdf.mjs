// Print an HTML file to PDF with headless Chrome. Usage: node tools/print_pdf.mjs in.html out.pdf [port]
import { launch } from "./cdp.mjs";
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const [inp, out, port = "9341"] = process.argv.slice(2);
const b = await launch({ port: Number(port) });
try {
  await b.goto(pathToFileURL(resolve(inp)).href, 1500);
  await b.evaluate("Promise.all(Array.from(document.images).map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; })))");
  const broken = await b.evaluate("Array.from(document.images).filter(i => !i.naturalWidth).map(i => i.src)");
  if (broken.length) console.error("BROKEN IMAGES:", broken);
  const r = await b.send("Page.printToPDF", { preferCSSPageSize: true, printBackground: true, generateDocumentOutline: true, generateTaggedPDF: true, transferMode: "ReturnAsBase64" });
  writeFileSync(out, Buffer.from(r.data, "base64"));
  console.log("printed", out);
} finally { await b.close(); }
process.exit(0);
