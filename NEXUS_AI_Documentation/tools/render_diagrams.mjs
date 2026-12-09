// Render every diagrams/src/*.mmd to diagrams/svg/*.svg with one shared theme (Mermaid 11 in headless Chrome).
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { launch } from "./cdp.mjs";
const DIR = "C:/tempp/projects/NEXUS AI/NEXUS_AI_Documentation/diagrams";
const files = readdirSync(`${DIR}/src`).filter((f) => f.endsWith(".mmd")).filter((f) => process.argv.length < 3 || process.argv.slice(2).some((a) => f.includes(a)));
const blocks = files.map((f) => [f.replace(/\.mmd$/, ""), readFileSync(`${DIR}/src/${f}`, "utf8")]);
const theme = {
  theme: "base", fontFamily: "Inter, Segoe UI, Arial, sans-serif", fontSize: 17,
  themeVariables: {
    primaryColor: "#E3E6F8", primaryBorderColor: "#2E3280", primaryTextColor: "#0F1530",
    secondaryColor: "#F3EEFF", tertiaryColor: "#F7F8FC", lineColor: "#2A2F5A",
    clusterBkg: "#F4F5FB", clusterBorder: "#8F96C8", noteBkgColor: "#FFF8E6", noteBorderColor: "#E0B54A",
    actorBkg: "#0F1530", actorTextColor: "#FFFFFF", actorBorder: "#0F1530", signalColor: "#2A2F5A",
    labelBoxBkgColor: "#EEF0FB", activationBkgColor: "#E4DBFF", sequenceNumberColor: "#FFFFFF",
    edgeLabelBackground: "#FFFFFF", fontFamily: "Inter, Segoe UI, Arial, sans-serif",
  },
  flowchart: { htmlLabels: true, curve: "basis", padding: 14, nodeSpacing: 40, rankSpacing: 50 },
  sequence: { mirrorActors: false, showSequenceNumbers: true, actorMargin: 30, wrap: true, width: 140, messageFontSize: 16, noteFontSize: 15, actorFontSize: 16 },
  er: { layoutDirection: "TB" },
};
const b = await launch({ port: 9335 });
await b.goto("https://cdn.jsdelivr.net/npm/mermaid@11/package.json", 300);
const result = await b.evaluate(`(async () => {
  const { default: mermaid } = await import("https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs");
  mermaid.initialize(Object.assign({ startOnLoad: false, securityLevel: "strict" }, ${JSON.stringify(theme)}));
  const out = {}; const fails = {};
  for (const [name, src] of ${JSON.stringify(blocks)}) {
    try { out[name] = (await mermaid.render("d" + Math.random().toString(36).slice(2), src)).svg; }
    catch (e) { fails[name] = String(e.message || e).slice(0, 300); }
  }
  return { out, fails, version: mermaid.version || "11" };
})()`);
// Mermaid emits HTML void tags (<br>) inside foreignObject; close them so each SVG is valid standalone XML.
const xmlSafe = (s) => s.replace(/<(br|hr|img)(\s[^>]*?)?(?<!\/)>/g, (_, t, a = "") => `<${t}${a}/>`);
for (const [name, svg] of Object.entries(result.out)) writeFileSync(`${DIR}/svg/${name}.svg`, xmlSafe(svg));
console.log("rendered", Object.keys(result.out).length, "of", blocks.length);
for (const [n, e] of Object.entries(result.fails)) console.log("FAIL", n, e);
await b.close();
process.exit(0);
