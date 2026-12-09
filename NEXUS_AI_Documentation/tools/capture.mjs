// Capture real screenshots of the locally running NEXUS AI app (http://localhost:3000).
// Usage: node capture.mjs <password-file> [only-id ...]
// Signs in with the local test account through the app's own proxy; nothing is edited.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { launch } from "./cdp.mjs";

const BASE = "http://localhost:3000";
const OUT = "C:/tempp/projects/NEXUS AI/NEXUS_AI_Documentation/assets/screenshots";
const EMAIL = "wf-demo@example.com";
const password = readFileSync(process.argv[2], "utf8").trim();
const only = new Set(process.argv.slice(3));
mkdirSync(OUT, { recursive: true });

const b = await launch({ port: 9334 });
await b.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });

async function shot(id, url, { full = true, maxHeight = 2200, settle = 2500, before } = {}) {
  if (only.size && !only.has(id)) return;
  await b.goto(BASE + url, settle);
  await b.evaluate(`(() => { const s = document.createElement("style"); s.textContent = "nextjs-portal{display:none!important}"; document.head.appendChild(s); })()`);
  if (before) { await b.evaluate(before); await new Promise((r) => setTimeout(r, 1200)); }
  const h = full ? Math.min(maxHeight, await b.evaluate("document.documentElement.scrollHeight")) : 900;
  const res = await b.send("Page.captureScreenshot", {
    format: "png", captureBeyondViewport: full, clip: { x: 0, y: 0, width: 1440, height: h, scale: 1 },
  });
  writeFileSync(`${OUT}/${id}.png`, Buffer.from(res.data, "base64"));
  const title = await b.evaluate("document.title");
  console.log(id, url, `${h}px`, "|", title);
}

// Sign-in page first, before signing in.
await shot("23-4-sign-in", "/sign-in", { full: false });

await b.goto(BASE + "/sign-in", 800);
const status = await b.evaluate(`fetch("/api/v1/auth/login", {method: "POST", headers: {"content-type": "application/json"},
  body: JSON.stringify({email: ${JSON.stringify(EMAIL)}, password: ${JSON.stringify(password)}})}).then(r => r.status)`);
console.log("sign-in status", status);
if (status !== 200) { await b.close(); process.exit(1); }

await b.goto(BASE + "/", 2500); // lets the app pick and store the active organization
await b.goto(BASE + "/agents", 2500);
const ids = await b.evaluate(`(async () => {
  const me = await fetch("/api/v1/users/me").then(r => r.json());
  const m = (me.memberships || me.organizations || [])[0] || {};
  const org = m.organization_id || m.id || (m.organization && m.organization.id);
  const j = (u) => fetch(u, {headers: {"X-Organization-ID": org}}).then(r => r.ok ? r.json() : null);
  const agents = await j("/api/v1/agents") || [];
  const tasksRaw = await j("/api/v1/tasks?limit=20");
  const tasks = Array.isArray(tasksRaw) ? tasksRaw : (tasksRaw?.items || []);
  return { agents: agents.map(a => [a.id, a.name]), tasks: tasks.slice(0, 5).map(t => [t.id, t.status, t.title]) };
})()`);
console.log(JSON.stringify(ids));
const research = ids.agents.find(([, n]) => n === "Research Agent")?.[0];
console.log("cookies", (await b.send("Network.getCookies", {urls: [BASE]})).cookies.map(c => c.name).join(","));

const pages = [
  ["13-1-dashboard", "/"],
  ["13-2-command-center", "/command-center"],
  ["13-3-tasks", "/tasks"],
  ["7-7-agents", "/agents"],
  ["7-6-agent-studio", `/agents/${research}`],
  ["11-4-approvals", "/approvals"],
  ["12-3-workflows", "/workflows"],
  ["14-1-sales", "/intelligence/sales"],
  ["15-1-customers", "/intelligence/customers"],
  ["16-1-knowledge-documents", "/knowledge/documents"],
  ["16-2-knowledge-search", "/knowledge"],
  ["17-1-finance", "/intelligence/finance"],
  ["18-1-marketing", "/intelligence/marketing"],
  ["19-1-operations", "/intelligence/operations"],
  ["20-1-executive", "/intelligence/executive"],
  ["21-1-members", "/settings/members"],
  ["21-1b-roles", "/settings/roles"],
  ["21-2-organization", "/settings/organization"],
  ["21-3-preferences", "/preferences"],
  ["21-4-audit-log", "/audit-logs"],
  ["21-5-plan-usage", "/settings/billing"],
  ["25-3-integrations", "/integrations"],
  ["25-3b-marketplace", "/integrations/marketplace"],
  ["10-3-activity", "/activity"],
  ["28-research-placeholder", "/research"],
];
for (const [id, url] of pages) await shot(id, url);
await b.close();
