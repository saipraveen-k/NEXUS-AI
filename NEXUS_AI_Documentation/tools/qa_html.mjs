// QA of a built HTML book in print layout: overflow, broken internal links, broken images, duplicate ids.
import { launch } from "./cdp.mjs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const [inp, port = "9351"] = process.argv.slice(2);
const b = await launch({ port: Number(port) });
await b.send("Emulation.setEmulatedMedia", { media: "print" });
await b.send("Emulation.setDeviceMetricsOverride", { width: 650, height: 1000, deviceScaleFactor: 1, mobile: false });
await b.goto(pathToFileURL(resolve(inp)).href, 1500);
const res = await b.evaluate(`(() => {
  const ids = new Map(); document.querySelectorAll('[id]').forEach(e => ids.set(e.id, (ids.get(e.id)||0)+1));
  const dupIds = [...ids].filter(([k,v]) => v > 1).map(([k]) => k);
  const badLinks = [...document.querySelectorAll('a[href^="#"]')].map(a => a.getAttribute('href').slice(1)).filter(h => !ids.has(h));
  const brokenImgs = [...document.images].filter(i => !i.naturalWidth).map(i => i.src);
  const over = [];
  document.querySelectorAll('section.unit, section.front, section.atlas').forEach(sec => {
    const limit = sec.getBoundingClientRect().right + 1;
    sec.querySelectorAll('table, pre, p, li, figure, img, .tablewrap, code, h2, h3').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.right > limit && !el.closest('figure.wide') ) over.push((el.tagName + ' ' + (el.textContent||el.src||'').slice(0,70)).replace(/\s+/g,' ') + ' +' + Math.round(r.right - limit) + 'px');
    });
  });
  const ext = [...document.querySelectorAll('a[href^="http"]')].length;
  return { dupIds: [...new Set(dupIds)].slice(0,20), badLinks: [...new Set(badLinks)].slice(0,40), nBad: badLinks.length, brokenImgs, over: over.slice(0,40), nOver: over.length, ext, links: document.querySelectorAll('a[href^="#"]').length };
})()`);
console.log(JSON.stringify(res, null, 1));
await b.close(); process.exit(0);
