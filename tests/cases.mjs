// Test cases. Each test calls t.brk(snippet) once: in control runs the snippet breaks the feature, and the test must then fail.
// bug: the number in the local bug register. Keep page snippets small; the page's own globals (IT, R, MAKES, FAV, …) are reachable.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const PAGES = ['obenseuer-dashboard.html', 'obenseuer-dashboard-uk.html', 'obenseuer-dashboard-fi.html'];
const rows = 'document.querySelectorAll("#body tr a.nm").length';

export const TESTS = [
{ name: 'boot-all-languages', run: async t => {
  for (const pg of PAGES) { await t.open(pg, '#/recipes');
    t.ok(await t.ev('typeof D==="object" && R.length>100'), pg + ': data not loaded');
    t.ok(await t.ev(rows) > 0 || await t.ev('document.querySelector("#rstatus")!=null'), pg + ': recipe list missing'); }
  await t.brk('setTimeout(()=>{ throw new Error("control") },0)'); await t.sleep(100); } },

{ name: 'risk-tag-filters', bug: 'B1', run: async t => {
  await t.open(undefined, '#/recipes');
  const k = await t.ev('const b=document.querySelector("#body [data-rkf]"); return b && b.dataset.rkf'); t.ok(k, 'no risk tag in the list');
  await t.brk('document.querySelectorAll("#body [data-rkf]").forEach(b=>b.removeAttribute("data-rkf"))');
  await t.ev('document.querySelector("#body .rk").click(); return 1'); await t.sleep(200);
  t.eq(await t.ev('location.hash'), '#/recipes', 'risk tag left the page');
  t.eq(await t.ev('st.risk'), k, 'risk filter not set');
  t.ok(await t.ev(`[...document.querySelectorAll("#body tr")].filter(tr=>tr.querySelector("a.nm")).every(tr=>tr.querySelector('[data-rkf="${k}"]'))`), 'list shows rows without that risk'); } },

{ name: 'chip-opens-item', bug: 'B2', run: async t => {
  await t.open(undefined, '#/recipes');
  const r = await t.ev('const w=+Object.keys(IT).find(k=>IT[k].n==="Dirty Water"); const r=R.find(r=>r.i.some(([k])=>k===w)); return r && [r.id,w]');
  t.ok(r, 'no recipe with Dirty Water'); await t.ev(`location.hash="#/r/${r[0]}"; return 1`); await t.sleep(700);
  await t.brk(`document.querySelectorAll('#dBody a.fchip[href="#/i/${r[1]}"]').forEach(a=>a.setAttribute("href","#/r/1"))`);
  t.ok(await t.ev(`!!document.querySelector('#dBody a.fchip[href="#/i/${r[1]}"]')`), 'Dirty Water chip does not open the item page');
  t.ok(await t.ev(`[...document.querySelectorAll('#dBody a.fchip[href^="#/r/"]')].every(a=>{ const m=R.find(x=>x.id==a.getAttribute("href").slice(4)); return m && m.o.length; })`), 'a chip links to a recipe that does not exist'); } },

{ name: 'planbar-hidden-when-empty', bug: 'B3', run: async t => {
  await t.open(undefined, '#/tenement');
  await t.brk('document.getElementById("planBar").hidden=false; document.getElementById("planBar").style.display="flex"');
  t.ok(await t.ev('const b=document.getElementById("planBar"); return !b || getComputedStyle(b).display==="none"'), 'plan bar visible with an empty plan'); } },

{ name: 'pip-unplans-upward', bug: 'B6', run: async t => {
  await t.open(undefined, '#/tenement');
  const g = await t.ev('const g=document.querySelector("[data-bpg]"); return [...g.querySelectorAll("[data-bpk]")].map(b=>+b.dataset.bpk)');
  t.ok(g.length >= 3, 'first group has fewer than 3 levels');
  await t.ev(`document.querySelector('[data-bpk="${g[2]}"]').click(); return 1`); await t.sleep(200);
  t.ok(await t.ev(`${JSON.stringify(g.slice(0, 3))}.every(k=>rPlan[k])`), 'clicking level 3 did not plan levels 1-3');
  await t.brk(`document.querySelector('[data-bpk="${g[0]}"]').removeAttribute("data-bpk")`);
  await t.ev(`const b=document.querySelector('[data-bpk="${g[0]}"]')||document.querySelector("[data-bpg] button"); b.click(); return 1`); await t.sleep(200);
  t.ok(await t.ev(`${JSON.stringify(g)}.every(k=>!rPlan[k])`), 'clicking planned level 1 did not remove it and the levels above'); } },

{ name: 'plan-prune-auto', bug: 'B10', run: async t => {
  await t.open(undefined, '#/tenement');
  const k = await t.ev('const g=x=>document.querySelector(`[data-bpk="${x}"]`)?.closest("[data-bpg]")?.dataset.bpg; return RN.findIndex((x,i)=>g(i)&&x.pi.some(j=>g(j)&&g(j)!==g(i)))');
  t.ok(k >= 0, 'no upgrade with a prerequisite in another row');
  await t.ev(`document.querySelector('[data-bpk="${k}"]').click(); return 1`); await t.sleep(200);
  const n = await t.ev('Object.keys(rPlan).length'); t.ok(n > 1, 'prerequisites were not pulled in');
  await t.brk('planPrune=()=>0');
  await t.ev(`document.querySelector('[data-bpk="${k}"]').click(); return 1`); await t.sleep(200);
  t.eq(await t.ev('Object.keys(rPlan).length'), 0, 'auto-added prerequisites stayed planned'); } },

{ name: 'machine-conditions', bug: 'B7', run: async t => {
  await t.open(undefined, '#/recipes');
  const id = await t.ev('const r=R.find(r=>r.o.some(([k])=>IT[k]&&IT[k].n==="Certificate of Authenticity")); return r&&r.id'); t.ok(id, 'no certificate recipe');
  await t.brk(`R.find(r=>r.id===${id}).rc=[]`);
  const names = await t.ev(`const r=R.find(r=>r.id===${id}); return mFor(r.st0,r).map(e=>(MI[e[2]]||{}).n)`);
  t.ok(names.length && names.every(n => /printing press/i.test(n)), 'certificate can be made on: ' + names.join(', '));
  t.ok(await t.ev('R.filter(r=>(r.rc||[]).length||(r.xc||[]).length).every(r=>{ const l=mFor(r.st0,r); return !l.some(e=>mOK(e,r)) || l.every(e=>mOK(e,r)); })'), 'a recipe lists a machine its conditions exclude'); } },

{ name: 'deeplink-langbar-nonmodal', bug: 'B8', run: async t => {
  await t.open(undefined, '#/i/10620', { fresh: true, wait: 1500 });
  await t.brk('const d=document.getElementById("lpDlg"); if(d){ d.close(); d.showModal(); }');
  const lp = await t.ev('const d=document.getElementById("lpDlg"); return d ? {open:d.open, modal:d.matches(":modal"), cls:d.className, hash:location.hash, ls:Object.keys(localStorage)} : {none:1, hash:location.hash, ls:Object.keys(localStorage)}');
  t.ok(lp.open && !lp.modal, 'language picker on a deep link: ' + JSON.stringify(lp));
  t.ok(await t.ev('document.getElementById("detail").open'), 'item panel did not open'); } },

{ name: 'first-visit-langbar-nonmodal', bug: 'B20', run: async t => {
  await t.size(1366);
  await t.open(undefined, '#/recipes', { fresh: true, wait: 1500 });
  await t.brk('const d=document.getElementById("lpDlg"); if(d){ d.close(); d.showModal(); }');
  const lp = await t.ev('const d=document.getElementById("lpDlg"); return d ? {open:d.open, modal:d.matches(":modal"), h:Math.round(d.getBoundingClientRect().height), w:Math.round(d.getBoundingClientRect().width)} : null');
  t.ok(lp && lp.open && !lp.modal, 'first-visit language picker is missing or blocks the page: ' + JSON.stringify(lp));
  t.ok(lp.h < 140 && lp.w < 1366 * 0.8, 'language bar too big: ' + JSON.stringify(lp));
  t.ok(await t.ev('document.querySelectorAll("#body tr a.nm").length > 0'), 'recipe list not shown behind the bar'); } },

{ name: 'discord-no-null', bug: 'B9', run: async t => {
  await t.open(undefined, '#/recipes');
  await t.brk('discordText=k=>"Profit null"');
  const bad = await t.ev('const ks=R.map(r=>"r:"+r.id).concat(Object.keys(IT).slice(0,300).map(k=>"i:"+k)); return ks.map(k=>[k,discordText(k)]).filter(([,s])=>/\\b(null|undefined|NaN)\\b/.test(s)).slice(0,3)');
  t.eq(bad.length, 0, 'Copy for Discord prints null/undefined/NaN, e.g. ' + JSON.stringify(bad[0])); } },

{ name: 'fatal-banner', bug: 'B11', allowErrors: true, run: async t => {
  await t.open(undefined, '#/recipes');
  await t.brk('const x=document.createElement("div"); x.id="fatalBar"; x.hidden=true; document.body.appendChild(x)');
  await t.ev('setTimeout(()=>{ throw new Error("test error") },0); return 1'); await t.sleep(300);
  t.ok(await t.ev('const b=document.getElementById("fatalBar"); return !!b && !b.hidden && !!b.querySelector("button.btn")'), 'no reset banner after a script error'); } },

{ name: 'favourites-filter', run: async t => {
  await t.open(undefined, '#/recipes');
  await t.ev('document.querySelector("#body tr .favb").click(); return 1'); await t.sleep(200);
  await t.brk('FAV.clear()');
  await t.ev('const c=document.getElementById("favOnly"); c.click(); return 1'); await t.sleep(300);
  t.eq(await t.ev(rows), 1, 'favourites filter row count'); } },

{ name: 'filter-counts-match', run: async t => {
  await t.open(undefined, '#/recipes');
  const k = await t.ev('document.querySelector("#body [data-rkf]").dataset.rkf');
  await t.ev('document.querySelector("#body .rk").click(); return 1'); await t.sleep(300);
  await t.brk('const tr=document.querySelector("#body tr"); tr.after(tr.cloneNode(true))');
  const [shown, n] = await t.ev(`[+document.querySelector("#rstatus b").textContent.replace(/\\D/g,""), ${rows}]`);
  t.eq(n, shown, 'status count and visible rows differ under the ' + k + ' filter'); } },

{ name: 'item-ways-to-get', run: async t => {
  await t.open(undefined, '#/i/10620', { wait: 1500 });
  const w = await t.ev('[...document.querySelectorAll("#dBody [data-waygo]")].map(b=>b.dataset.waygo)');
  t.ok(['shop', 'loot', 'make'].every(x => w.includes(x)), 'Apple ways: ' + w.join(','));
  await t.brk('document.querySelectorAll("#dBody [data-way]").forEach(x=>x.removeAttribute("data-way"))');
  t.ok(await t.ev('[...document.querySelectorAll("#dBody [data-waygo]")].every(b=>document.querySelector(`#dBody [data-way="${b.dataset.waygo}"]`))'), 'a ways chip has no box to jump to');
  t.ok(!(await t.ev('document.querySelector(".ways").innerText')).match(/undefined|NaN|null/), 'ways line prints undefined'); } },

{ name: 'item-shelf-and-learn', run: async t => {
  await t.open(undefined, '#/recipes');
  await t.brk('SVD.shelf.p=[]; LEARN={}');
  await t.ev('location.hash="#/i/10620"; return 1'); await t.sleep(900);
  t.ok(await t.ev('[...document.querySelectorAll("#dBody .ref h3")].some(h=>h.textContent.startsWith("Shelf life"))'), 'Apple shows no shelf life');
  const id = await t.ev('Object.keys(MAKES).find(k=>IT[k]&&!IT[k].grp&&(LEARN[MAKES[k][0].id]||[]).some(e=>e[0]==="book"))');
  t.ok(id, 'no item whose recipe comes from a book');
  await t.ev(`location.hash="#/i/${id}"; return 1`); await t.sleep(900);
  t.ok(await t.ev('[...document.querySelectorAll("#dBody .ref h3")].some(h=>h.textContent.startsWith("Learn the recipe"))'), 'crafted item shows no "Learn the recipe"'); } },

{ name: 'effect-filter', run: async t => {
  await t.open(undefined, '#/survival', { wait: 1500 });
  const opts = await t.ev('[...document.querySelectorAll("#vEff option")].map(o=>o.value).filter(Boolean)');
  await t.brk('document.querySelector("#vEff option[value=bleed]").value=""');
  for (const v of ['hunger', 'thirst', 'bleed', 'rad']) {
    t.ok(opts.includes(v), 'missing effect option ' + v);
    await t.ev(`const s=document.getElementById("vEff"); s.value="${v}"; s.dispatchEvent(new Event("change",{bubbles:true})); return 1`); await t.sleep(150);
    const [n, all] = await t.ev('const m=document.getElementById("vStatus").innerText.match(/(\\d+)\\D+(\\d+)/); return [+m[1],+m[2]]');
    t.ok(n > 0 && n < all, `effect ${v}: ${n} of ${all}`); } } },

{ name: 'recently-viewed', run: async t => {
  await t.open(undefined, '#/i/10620');
  await t.ev('location.hash="#/i/10000"; return 1'); await t.sleep(700);
  await t.brk('RECENT.length=0');
  await t.ev('document.getElementById("detail").close(); document.getElementById("gsBtn").click(); return 1'); await t.sleep(300);
  const txt = await t.ev('document.getElementById("gsList").innerText');
  t.ok(/Recently viewed/i.test(txt) && txt.includes('Apple') && txt.includes('Wine'), 'recently viewed not in Ctrl+K: ' + txt.slice(0, 80)); } },

{ name: 'search-speed', run: async t => {
  await t.open(undefined, '#/recipes');
  await t.brk('const o=gsSearch; gsSearch=q=>{ const e=performance.now()+40; while(performance.now()<e); return o(q); }');
  const m = await t.ev(`gsIdx=null; let a=performance.now(); gsIndex(); const build=performance.now()-a; const qs=["app","beer","wine bottle","iron","copper wire","forge","mush","x","ra","printing"]; const ts=[];
    for(const q of qs){ a=performance.now(); gsSearch(q); ts.push(performance.now()-a); } ts.sort((x,y)=>x-y); return {build, med:ts[5], max:ts[9]}`);
  t.ok(m.build < 400, `search index build ${m.build.toFixed(0)} ms (limit 400)`);
  t.ok(m.med < 25 && m.max < 80, `search ${m.med.toFixed(1)} ms median, ${m.max.toFixed(1)} ms max (limits 25 / 80)`); } },

{ name: 'offline-app', timeout: 90000, run: async t => {
  if (!fs.existsSync(path.join(HERE, '..', 'sw.js')) && !fs.existsSync(path.join(HERE, '..', '..', 'sw.js'))) return { skip: 'sw.js not built (run make_pwa.py)' };
  await t.open(undefined, '#/recipes');
  const ok = await t.ev('if(!navigator.serviceWorker) return false; await navigator.serviceWorker.ready; for(let i=0;i<100&&!navigator.serviceWorker.controller;i++) await new Promise(r=>setTimeout(r,100)); return !!navigator.serviceWorker.controller');
  t.ok(ok, 'service worker did not take control');
  t.ok(await t.ev('(await caches.keys()).some(k=>k.startsWith("ob-"))'), 'no offline cache');
  t.ok(await t.ev('!!document.querySelector(\'link[rel=manifest]\')'), 'no manifest link');
  await t.brk('for(const r of await navigator.serviceWorker.getRegistrations()) await r.unregister(); for(const k of await caches.keys()) await caches.delete(k)');
  await t.offline(true); await t.reload(1500);
  const up = await t.ev('typeof D==="object" && R.length>100').catch(() => false); await t.offline(false);
  t.ok(up, 'page does not load offline'); } },

{ name: 'level-states-not-colour-only', run: async t => {
  await t.open(undefined, '#/tenement');
  await t.ev('const ks=[...document.querySelectorAll("[data-bpg]")[0].querySelectorAll("[data-bpk]")].map(b=>b.dataset.bpk); localStorage.setItem("ob-rdone",JSON.stringify({[ks[0]]:true})); localStorage.setItem("ob-rplan",JSON.stringify({[ks[1]]:true})); return 1');
  await t.reload();
  await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.bppips button::after{content:none!important}.bppips button{outline:none!important}</style>")');
  const r = await t.ev('const d=document.querySelector(".bppips button.s-done"), p=document.querySelector(".bppips button.s-plan"); return [d&&getComputedStyle(d,"::after").content, p&&getComputedStyle(p).outlineStyle]');
  t.ok(r[0] && r[0].includes('✓'), 'done level has no check mark: ' + r[0]);
  t.eq(r[1], 'dashed', 'planned level outline'); } },

{ name: 'hidden-buttons-hide', bug: 'B14', run: async t => {
  await t.size(1366);   // below 1024 px the install button is always in More
  await t.open(undefined, '#/i/10620');
  await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.iconbtn[hidden]{display:grid!important}</style>")');
  const vis = await t.ev('[...document.querySelectorAll(".topbar [hidden], #detail [hidden]")].filter(e=>getComputedStyle(e).display!=="none").map(e=>e.id||e.className)');
  t.eq(vis.length, 0, 'elements marked hidden are still shown: ' + vis.join(', ')); } },

{ name: 'learn-box-any-maker', bug: 'B16', run: async t => {
  await t.open(undefined, '#/recipes');
  const id = await t.ev('Object.keys(MAKES).find(k=>IT[k]&&!IT[k].grp&&MAKES[k].length>1&&!(LEARN[MAKES[k][0].id]||[]).some(e=>e[0]!=="known")&&!MAKES[k][0].req&&MAKES[k].some(r=>(LEARN[r.id]||[]).some(e=>e[0]!=="known")))');
  if (!id) return { skip: 'no item whose first recipe is known and a later one must be learned' };
  await t.brk('LEARN={}');
  await t.ev(`location.hash="#/i/${id}"; return 1`); await t.sleep(900);
  t.ok(await t.ev('[...document.querySelectorAll("#dBody .ref h3")].some(h=>h.textContent.startsWith("Learn the recipe"))'), 'no "Learn the recipe" box for item ' + id); } },

{ name: 'bad-saved-lists', bug: 'B17', run: async t => {
  await t.open(undefined, '#/recipes'); await t.ev(`localStorage.setItem("ob-recent","{}"); localStorage.setItem("ob-fav","{}"); return 1`);
  await t.open(undefined, '#/i/10620');
  await t.brk('setTimeout(()=>{ throw new Error("control") },0)');
  await t.ev('document.getElementById("detail").close(); document.getElementById("gsBtn").click(); return 1'); await t.sleep(300);
  t.ok(await t.ev('document.getElementById("gsList").innerText.includes("Apple")'), 'recently viewed broken after bad saved data'); } },

{ name: 'manifest-per-language', bug: 'B18', run: async t => {
  if (!fs.existsSync(path.join(HERE, '..', 'manifest-uk.webmanifest')) && !fs.existsSync(path.join(HERE, '..', '..', 'manifest-uk.webmanifest'))) return { skip: 'manifests not built (run make_pwa.py)' };
  for (const [pg, want] of [['obenseuer-dashboard.html', 'obenseuer-dashboard.html'], ['obenseuer-dashboard-uk.html', 'obenseuer-dashboard-uk.html'], ['obenseuer-dashboard-fi.html', 'obenseuer-dashboard-fi.html']]) {
    await t.open(pg, '#/recipes');
    if (pg.includes('-fi')) await t.brk('document.querySelector("link[rel=manifest]").href="manifest.webmanifest"');
    const su = await t.ev('const m=await (await fetch(document.querySelector("link[rel=manifest]").href)).json(); return m.start_url');
    t.ok(su.endsWith(want), `${pg}: the installed app would open ${su}`); } } },

{ name: 'ctrl-k-opens-search', run: async t => {
  await t.open(undefined, '#/recipes');
  await t.brk('document.addEventListener("keydown",e=>e.stopImmediatePropagation(),true)');
  await t.ev('document.body.dispatchEvent(new KeyboardEvent("keydown",{key:"k",code:"KeyK",ctrlKey:true,bubbles:true})); return 1'); await t.sleep(300);
  t.ok(await t.ev('document.getElementById("gsDlg").open'), 'Ctrl+K (promised in the tips and the button title) does not open search'); } },

{ name: 'all-tabs-reachable', bug: 'B21', timeout: 200000, run: async t => {
  // every section is either fully visible in the top bar or listed under More, at every window width
  const probe = `const nav=document.getElementById("nav"), nr=nav.getBoundingClientRect(), all=[...nav.querySelectorAll("a")].map(a=>a.getAttribute("href"));
    const shown=[...nav.querySelectorAll("a")].filter(a=>!a.classList.contains("ov")).filter(a=>{const r=a.getBoundingClientRect(); return r.width>0 && r.right<=nr.right+1 && r.left>=nr.left-1;}).map(a=>a.getAttribute("href"));
    const menu=[...document.querySelectorAll("#navMenu a")].map(a=>a.getAttribute("href"));
    const box=e=>e&&!e.hidden&&e.getBoundingClientRect().width?e.getBoundingClientRect():null, mb=box(document.getElementById("navMore")), rb=box(document.querySelector(".tb-r"));
    const lastTab=[...nav.querySelectorAll("a")].filter(a=>!a.classList.contains("ov")).map(box).filter(Boolean).pop();
    const hit=(x,y)=>x&&y&&x.right>y.left+1&&x.left<y.right-1&&x.bottom>y.top+1&&x.top<y.bottom-1, rbs=[...document.querySelectorAll(".tb-r > *")].map(box).filter(Boolean);
    const overlap=(rbs.some(r=>hit(mb,r))?"More under right buttons ":"")+(hit(lastTab,mb)?"tab under More":"");
    return {overlap, lost: all.filter(h=>!shown.includes(h)&&!menu.includes(h)).map(h=>{const a=nav.querySelector("a[href='"+h+"']").getBoundingClientRect(); return h+"("+Math.round(a.right-nr.right)+"px)";}), shown: shown.length}`;
  const bad = [];
  for (const pg of PAGES) for (const w of [1920, 1366, 1143, 1024, 800, 375]) { await t.size(w);
    for (const h of pg === PAGES[0] ? ['#/recipes', '#/survival', '#/i/10620'] : ['#/survival']) {   // UA/FI: one page per width (time limit)
      await t.open(pg, h, { wait: 900 });
      const r = await t.ev(probe); if (r.lost.length) bad.push(`${pg} ${h} at ${w}px: unreachable ${r.lost.join(' ')}`);
      if (r.overlap) bad.push(`${pg} ${h} at ${w}px: ${r.overlap}`);
      if (w >= 1143 && r.shown < 3) bad.push(`${pg} ${h} at ${w}px: only ${r.shown} tabs in the bar`); } }
  // sweep 1000-1400 px in all languages, with the Live button in its widest state too
  for (const pg of PAGES) for (const w of [1000, 1100, 1200, 1280, 1400]) { await t.size(w); await t.open(pg, '#/recipes', { wait: 700 });
    for (const st of ['off', 'wide']) { if (st === 'wide') { await t.ev('const b=document.querySelector("#liveBtn .lbl"); b.textContent=b.textContent+" · 23:59 · connected"; return 1'); await t.sleep(250); }
      const r = await t.ev(probe); if (r.overlap || r.lost.length) bad.push(`${pg} at ${w}px (${st}): ${r.overlap} ${r.lost.join(' ')}`); } }
  await t.size(1143); await t.open(undefined, '#/survival', { wait: 900 });
  await t.brk('const a=[...document.querySelectorAll("#nav a")].filter(a=>!a.classList.contains("ov")).pop(); a.style.marginLeft="2000px"');
  const r = await t.ev(probe); if (r.lost.length) bad.push('control: ' + r.lost.join(' '));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'share-preview-and-favicon', bug: 'B22', run: async t => {
  // link cards (LinkedIn, Discord...) need og:title/description/image with a full https address; tabs need a favicon
  const probe = src => `const d = ${src ? `new DOMParser().parseFromString(await (async()=>{ for (const u of ${JSON.stringify(src)}) { const r=await fetch(u); if (r.ok) return r.text(); } return ""; })(), "text/html")` : 'document'};
    const m=n=>(d.querySelector('meta[property="'+n+'"]')||{}).content||"", img=m("og:image"), rel=img.split("/").slice(4).join("/");
    const icon=d.querySelector('link[rel="icon"]'), ok=async u=>{ try{ const r=await fetch(u); return r.ok && (r.headers.get("content-type")||"").startsWith("image/"); }catch(e){ return false; } };
    return {title:m("og:title"), desc:m("og:description"), abs:img.startsWith("https://"), dup:d.querySelectorAll('meta[property="og:image"]').length,
      img:await ok(rel), icon:!!icon && await ok(icon.getAttribute("href"))}`;
  const bad = [];
  for (const pg of PAGES) { await t.open(pg, '#/recipes', { wait: 600 });
    const r = await t.ev(probe()); if (!r.title || !r.desc || !r.abs || r.dup !== 1 || !r.img || !r.icon) bad.push(pg + ' ' + JSON.stringify(r)); }
  const r0 = await t.ev(probe(['index.html', 'obenseuer/site/index.html']))  /* live site: index.html; local build: the project copy */; if (!r0.title || !r0.abs || r0.dup !== 1 || !r0.img || !r0.icon) bad.push('start page ' + JSON.stringify(r0));
  await t.brk('document.querySelectorAll(\'meta[property="og:image"], link[rel="icon"]\').forEach(e=>e.remove())');
  const r = await t.ev(probe()); if (!r.abs || !r.icon) bad.push('control: ' + JSON.stringify(r));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'tips-cover-every-page', bug: 'B23', timeout: 120000, run: async t => {
  // every page (except About and Help) has a tour; every tip points at something on its page and has text in all languages
  const bad = []; await t.size(1366);
  for (const pg of PAGES) {
    await t.open(pg, '#/recipes', { wait: 600 });
    const info = await t.ev('return {tabs: TABS.filter(x=>x!=="about"&&x!=="help"), tips: TIPS.map(x=>({id:x.id, tab:x.tab||"", sel:x.sel, txt:L(x.k), k:x.k}))}');
    for (const x of info.tips) if (!x.txt || x.txt === x.k) bad.push(`${pg}: tip ${x.id} has no text`);
    if (pg !== PAGES[0]) continue;
    for (const tab of info.tabs) if (!info.tips.some(x => x.tab === tab)) bad.push(`page ${tab} has no tip`);
    for (const tab of ['', ...info.tabs]) {
      await t.ev(`location.hash="#/${tab || 'recipes'}"; return 1`); await t.sleep(700);
      for (const x of info.tips.filter(x => x.tab === tab && x.id !== 'inst'))   /* inst: the button only shows when the browser offers installing */
        if (!(await t.ev(`const e=document.querySelector(${JSON.stringify(x.sel)}); return !!e && e.getBoundingClientRect().width>0`))) bad.push(`tip ${x.id}: ${x.sel} not found on ${tab || 'recipes'}`); } }
  await t.open(undefined, '#/help', { wait: 600 });
  await t.ev('localStorage.removeItem("ob-tipsoff"); document.querySelector(\'[data-tour="survival"]\').click(); return 1'); await t.sleep(1500);
  const box = await t.ev('const b=document.getElementById("tipBox"); return b && !b.hidden ? b.innerText : ""');
  if (!/effect/i.test(box)) bad.push('Survival tour did not show its tip: ' + box.slice(0, 80));
  await t.brk('TIPS.push({id:"broken", tab:"skills", sel:"#noSuchThing", k:"tip_ksk"}); TIPS.splice(TIPS.findIndex(x=>x.tab==="crime"), 99)');
  const c = await t.ev('return [TIPS.some(x=>x.tab==="crime"), !!document.querySelector("#noSuchThing")]');
  if (!c[0] || c[1]) bad.push('control: page without tips / missing target');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'loot-names-readable', bug: 'B24', run: async t => {
  // loot sources show readable names and the right kind: container vs shop stock (player report: mine cabinets drop motors)
  const bad = []; const want = {'obenseuer-dashboard.html': 'Steel cabinet in the mines', 'obenseuer-dashboard-uk.html': 'Сталева шафа в шахтах', 'obenseuer-dashboard-fi.html': 'Teräskaappi kaivoksissa'};
  for (const pg of PAGES) {
    await t.open(pg, '#/i/19140', { wait: 1500 });
    const r = await t.ev(`const b=document.querySelector('[data-way="loot"]'); const cats=Object.values(D.feat.ask_world?D.feat.ask_world.cats||{}:{}); return {txt:b?b.innerText:"", unnamed:(ASK.src.cats||[]).map(c=>c[0]).filter(c=>!LOOTN.names[c]&&!LOOTN.shop[c])}`);
    if (!r.txt.includes(want[pg])) bad.push(`${pg}: mine cabinet not named (${r.txt.slice(0, 120)})`);
    if (/MinesSteelCabinet|shop stock or refill/.test(r.txt)) bad.push(`${pg}: raw category name or old label`);
    if (r.unnamed.length) bad.push(`${pg}: unnamed categories ${r.unnamed.slice(0, 5).join(', ')}`); }
  // the player's question: are the locked mine cabinets on the loot map? link -> Mines map, locked container, sane rare chance
  const m = await t.ev(`const b=document.querySelector('[data-way="loot"]'); const a=[...b.querySelectorAll('a')].find(x=>x.dataset.mapcat==="MinesSteelCabinet"); const placed=MAPCATN().get("MinesSteelCabinet"); if(a) a.click(); return {linked:!!a, placed:+placed||0}`);
  await t.sleep(2500);
  const mm = await t.ev(`const f=gmSrc.loot?gmSrc.loot.getFeatures():[]; const p=f.length?gmPopup(f.slice(0,1)):""; return {map:gmKey, dots:f.length, locked:p.includes(L("lt_lockc")), pct:Math.max(0,...[...p.matchAll(/([\d.,]+)\s?%/g)].map(x=>parseFloat(x[1].replace(",",""))))}`);
  if (!m.linked || m.placed < 20) bad.push('mine cabinet not on the loot map ' + JSON.stringify(m));
  if (mm.map !== 'mines' || mm.dots < 5 || !mm.locked || mm.pct > 100) bad.push('map view wrong ' + JSON.stringify(mm));
  await t.open(PAGES[PAGES.length - 1], '#/i/19140', { wait: 1500 });
  await t.brk('LOOTN.names={}; LOOTN.shop={}; location.hash="#/recipes"; setTimeout(()=>location.hash="#/i/19140",50)'); await t.sleep(900);
  const c = await t.ev(`const b=document.querySelector('[data-way="loot"]'); return b?b.innerText:""`);
  if (!c.includes(want[PAGES[PAGES.length - 1]])) bad.push('after reload: mine cabinet not named');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'osrat-layer-and-guide', run: async t => {
  // Osrat signal spots on the map (player request) and the guide card on Quests with a working map button
  const bad = [];
  await t.open(undefined, '#/quests', { wait: 1200 });
  const r = await t.ev(`const b=document.getElementById("osratBox"); return {shown:!!b&&!b.hidden, links:b?b.querySelectorAll("a.lnk").length:0, total:Object.values(MLD.osrat||{}).flat().length, enc:Object.values(MLD.osrat||{}).flat().filter(x=>x[2]).length}`);
  if (!r.shown || r.links < 3) bad.push('guide card missing ' + JSON.stringify(r));
  if (r.total < 20 || r.enc < 5) bad.push('too few Osrat spots ' + JSON.stringify(r));
  await t.ev('document.getElementById("osratMap").click(); return 1'); await t.sleep(2000);
  const m = await t.ev(`return {hash:location.hash, on:!!GM.osrat, dots:gmSrc&&gmSrc.osrat?gmSrc.osrat.getFeatures().length:0}`);
  if (m.hash !== '#/map' || !m.on || m.dots < 10) bad.push('map button did not show the layer ' + JSON.stringify(m));
  await t.brk('MLD.osrat={}; gmRefresh("osrat")'); await t.sleep(300);
  const c = await t.ev('return gmSrc.osrat.getFeatures().length');
  if (c < 10) bad.push('layer not drawn after refresh');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'live-places-every-interior', bug: 'B26', run: async t => {
  // found with the real game: indoors (own apartment, most shops, all mine buildings) Live had no map position, so no dot and no nearest shops
  const bad = [];
  await t.open(undefined, '#/map', { wait: 1200 });
  const r = await t.ev(`LIV.lastOut=null; const N=(FEAT.live.names||[]).filter(n=>/^Interior /.test(n)&&!/Test|Empty|Player Canal Saunas/.test(n)); const miss=N.filter(n=>{ const w=lvWhere({scene:n,idx:-1,pos:[0,0,0]}); return !w.m; }); return {n:N.length, miss}`);
  if (r.n < 80 || r.miss.length) bad.push(`${r.miss.length} of ${r.n} interiors unplaced: ${r.miss.slice(0, 6).join(', ')}`);
  const p = await t.ev(`const e=document.getElementById("livePromo"); e.hidden=true; return e.offsetHeight`);
  if (p !== 0) bad.push('hidden Live banner still takes space');
  await t.brk('delete FEAT.live.doors'); 
  const c = await t.ev(`LIV.lastOut=null; return lvWhere({scene:"Interior Player Tenement",idx:-1,pos:[0,0,0]}).m`);
  if (!c) bad.push('own apartment not placed');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'live-hud-readable', bug: 'B29', run: async t => {
  // tested with the real game: names were squeezed to zero by long notes, "≈2 game min" was unclear, panel could not fold
  const bad = [];
  await t.open(undefined, '#/map', { wait: 1200 });
  const r = await t.ev(`LIV.on=true; LIV.ok=true; LIV.stale=false; LIV.d={ok:true,scene:"Open Sewer Bazaar",idx:-1,pos:[-30,0,18],yaw:90,time:{h:6,m:30,day:9,wd:1,dn:"Tuesday"},run:5,real:1};
    LIV.where=null; lvApply(); store("lvFold",false); lvHud();
    const h=document.getElementById("liveHud"), rows=[...h.querySelectorAll(".lvnear li")];
    return {rows:rows.length, narrow:rows.filter(li=>{ const a=li.querySelector("a"); return a && a.getBoundingClientRect().width<40; }).length,
      walk:/🚶/.test(h.innerText), leg:!!h.querySelector(".lvleg"), fold:!!h.querySelector("[data-lvfold]")}`);
  if (r.rows < 3 || r.rows > 5) bad.push('expected 3-5 shop rows, got ' + r.rows);
  if (r.narrow) bad.push(r.narrow + ' shop names squeezed below 40 px');
  if (!r.walk || !r.leg) bad.push('walking time not explained');
  await t.ev('document.querySelector("[data-lvfold]").click(); return 1'); await t.sleep(200);
  const f = await t.ev('return document.querySelectorAll("#liveHud .lvnear li").length');
  if (f !== 0) bad.push('fold button did not hide the list');
  await t.ev('store("lvFold",false); return 1');
  await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.livehud .lvnote{flex-basis:auto!important;white-space:nowrap!important}.livehud .lvnear li{flex-wrap:nowrap!important}.livehud .lvnear a{flex:0 1 0!important}</style>")');
  const c = await t.ev(`LIV.ok=true; LIV.d={ok:true,scene:"Open Sewer Bazaar",idx:-1,pos:[-30,0,18],yaw:90,time:{h:6,m:30,day:9,wd:1,dn:"Tuesday"},run:5,real:1}; document.getElementById("liveHud").__h=""; lvHud();
    return [...document.querySelectorAll("#liveHud .lvnear li")].filter(li=>{ const a=li.querySelector("a"); return a && a.getBoundingClientRect().width<40; }).length`);
  if (c) bad.push('names squeezed after re-render');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'livemap-window-usable', bug: 'B30', size: [1900, 980], run: async t => {
  // user report: the map-only window had no way back to the site and the map stayed tiny
  const bad = [];
  await t.open('obenseuer-dashboard.html?view=livemap', '#/map', { wait: 3000 });
  const r = await t.ev(`const v=gmMap.getView(), sz=gmMap.getSize(), M=MAPS[gmKey].extent, b=document.getElementById("gmBack");
    return {fill:Math.max((M[2]-M[0])/v.getResolution()/sz[0], (M[3]-M[1])/v.getResolution()/sz[1]), back:!!b&&!b.hidden&&b.getBoundingClientRect().width>0, href:b?b.getAttribute("href"):""}`);
  if (r.fill < 0.9) bad.push('map fills only ' + Math.round(r.fill * 100) + '% of the window');
  if (!r.back || /view=livemap/.test(r.href)) bad.push('no way back to the dashboard ' + JSON.stringify(r));
  await t.brk('document.getElementById("gmBack").hidden=true');
  const c = await t.ev('const b=document.getElementById("gmBack"); return !!b&&!b.hidden');
  if (!c) bad.push('back button hidden');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'map-after-start-elsewhere', bug: 'B31', run: async t => {
  // a returning user whose last page was the map, opening a link to another page: the map stayed blank when they went to it
  await t.open(undefined, '#/quests', { wait: 1500 });
  await t.ev('localStorage.setItem("ob-tab", JSON.stringify("map")); return 1');
  await t.reload(1500);
  t.ok(await t.ev('return curTab==="quests" && !gmMap'), 'setup: should start on quests with no map yet');
  await t.brk('dirtyTabs.delete("map")');
  await t.ev('location.hash="#/map"; return 1'); await t.sleep(2500);
  t.ok(await t.ev('return !!gmMap && gmMap.getLayers().getLength()>0'), 'map stayed blank after opening it'); } },

{ name: 'osrat-bodies-on-map', bug: 'B32', run: async t => {
  // player report: the Osrat layer must show the red glowing bodies (best signal), not only 30 trigger zones
  await t.open(undefined, '#/quests', { wait: 1500 });
  const r = await t.ev(`const a=Object.values(MLD.osrat).flat(); return {body:a.filter(x=>x[2]===2).length, red:a.filter(x=>x[2]===3).length, txt:document.getElementById("osratBox").innerText}`);
  t.ok(r.body >= 200 && r.red >= 50, 'too few bodies/red things on the map: ' + r.body + '/' + r.red);
  await t.brk('MLD.osrat={town:Object.values(MLD.osrat).flat().filter(x=>x[2]<2)}; renderOsrat()');
  const n = await t.ev('return Object.values(MLD.osrat).flat().filter(x=>x[2]===2).length');
  t.ok(n >= 200 && /bodies|тіл|ruumi/i.test(await t.ev('return document.getElementById("osratBox").innerText')), 'guide lost the bodies'); } },

{ name: 'osrat-sub-filters', bug: 'B43', run: async t => {
  // player question: "366 Osrat signals?" The layer mixed 17 signal zones with 244 bodies. Sub-filters: zones and encounters on by default,
  // bodies and things on demand; the count line names each kind.
  const bad = [];
  await t.open(undefined, '#/recipes', { wait: 600 });
  await t.ev('localStorage.setItem("ob-maplayers", JSON.stringify({shops:0,osrat:1})); return 1');
  await t.ev('location.hash="#/map"; return 1'); await t.reload(2000);
  await t.brk('GM.osk=[0,1,2,3]; gmRefresh("osrat")');   // control: everything on, as before
  const a = await t.ev(`const z=Object.values(MLD.osrat).flat(); return {drawn: gmCount.osrat, zones: (MLD.osrat.town||[]).filter(r=>r[2]<2).length,
    boxes: document.querySelectorAll("#gmLegend [data-osk]").length, on: [...document.querySelectorAll("#gmLegend [data-osk]")].map(x=>x.checked), st: document.getElementById("gmStatus").innerText}`);
  if (a.boxes !== 4) bad.push('expected 4 Osrat sub-toggles, got ' + a.boxes);
  if (JSON.stringify(a.on) !== '[true,true,false,false]') bad.push('default should be zones+encounters only: ' + JSON.stringify(a.on));
  if (a.drawn !== a.zones) bad.push(`town map draws ${a.drawn} Osrat markers, expected the ${a.zones} zones and encounters`);
  if (/bod|thing/i.test(a.st) || !/zone/i.test(a.st)) bad.push('count line should name zones/encounters only: ' + a.st);
  await t.ev('const c=document.querySelector("#gmLegend [data-osk=\'2\']"); c.click(); return 1'); await t.sleep(400);
  const b = await t.ev('return {drawn: gmCount.osrat, st: document.getElementById("gmStatus").innerText, saved: JSON.parse(localStorage.getItem("ob-maplayers")).osk}');
  if (b.drawn <= a.drawn + 100 || !/bodies/i.test(b.st) || !b.saved.includes(2)) bad.push('turning on red bodies did not add them: ' + JSON.stringify(b));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'tables-sortable-by-header', bug: 'B44', run: async t => {
  // shared pattern: every data table (6+ rows) sorts by header; tables ordered by meaning do not
  const bad = [];
  await t.open(undefined, '#/crime', { wait: 1500 });
  for (const tab of ['sourcing', 'money', 'survival', 'skills', 'crime']) { await t.ev(`location.hash="#/${tab}"; return 1`); await t.sleep(700); }   // tables are drawn when their tab opens
  await t.brk('tsEnhance=function(){}; document.getElementById("wjObj").closest("table").classList.remove("sortable")');   // control: no helper
  const want = ['gkBot','gkAlt','mSlotPl','vCure','wdMact','wdMread','wdMbed','wdSaunaBody','wjObj','wjAct','ktbl'];
  const r = await t.ev(`const tb=id=>{ const e=document.getElementById(id); return e && (e.tagName==="TABLE"?e:e.closest("table")); };
    return {miss: ${JSON.stringify(want)}.filter(id=>{ const x=tb(id); return !x || !x.classList.contains("sortable"); }),
            ordered: ["kEx","kLock","vNeeds","vDiff","vStart","wjEx","wdMbars"].filter(id=>{ const x=tb(id); return x && x.classList.contains("sortable"); }),
            hours: document.querySelectorAll("table.hours.sortable:not(#htbl)").length}`);
  if (r.miss.length) bad.push('not sortable: ' + r.miss.join(','));
  if (r.ordered.length || r.hours) bad.push('ordered tables made sortable: ' + r.ordered.join(',') + ' hours:' + r.hours);
  // click a header: rows follow it, a second click reverses
  const s = await t.ev(`const th=document.getElementById("wjObj").closest("table").tHead.rows[0].cells[2]; th.click(); const a=[...document.querySelectorAll("#wjObj tr")].map(r=>+r.cells[2].dataset.sort);
    th.click(); const b=[...document.querySelectorAll("#wjObj tr")].map(r=>+r.cells[2].dataset.sort); return {a:a.slice(0,3), b:b.slice(0,3), s:th.getAttribute("aria-sort")}`);
  if (!(s.a[0] >= s.a[1] && s.b[0] <= s.b[1] && s.s === 'ascending')) bad.push('header sort/reverse wrong: ' + JSON.stringify(s));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'table-sort-kept-after-redraw', bug: 'B45', run: async t => {
  // a search or filter redraws the table; the header sort must stay (memory for this visit only, never localStorage)
  const bad = [];
  await t.open(undefined, '#/survival', { wait: 1500 });
  await t.brk('TS.set=function(){ return TS; }');   // control: no memory
  await t.ev('const th=[...document.querySelectorAll("#vtbl thead th")].find(h=>/hunger/i.test(h.textContent)); th.click(); return 1'); await t.sleep(200);
  await t.ev('const q=document.getElementById("vq"); q.value="a"; q.dispatchEvent(new Event("input",{bubbles:true})); return 1'); await t.sleep(600);
  const r = await t.ev(`const ths=[...document.querySelectorAll("#vtbl thead th")], i=ths.findIndex(h=>/hunger/i.test(h.textContent));
    const v=[...document.querySelectorAll("#vtbl tbody tr")].map(r=>cellKey(r.cells[i])).filter(x=>typeof x==="number");
    return {sort: ths[i].getAttribute("aria-sort"), sorted: v.every((x,k)=>!k||v[k-1]>=x), n:v.length, ls: Object.keys(localStorage).filter(k=>/sort|ts/i.test(k))}`);
  if (r.sort !== 'descending' || !r.sorted || r.n < 5) bad.push('sort lost after redraw: ' + JSON.stringify(r));
  if (r.ls.length) bad.push('sort saved to localStorage: ' + r.ls);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'table-filter-box', bug: 'B46', run: async t => {
  // 15+ row tables without their own search get a filter box with "N of M shown" and, where a column is a clear category, a select
  const bad = [];
  await t.open(undefined, '#/crime', { wait: 1500 });
  await t.brk('tsFilter=function(){}');   // control: filter does nothing
  // the page may redraw the table after the box exists (seen on the live site): the box must then act on the new table
  await t.ev('const old=document.getElementById("wjObj").closest("table"), nw=old.cloneNode(true); old.replaceWith(nw); return 1'); await t.sleep(400);
  const r = await t.ev(`const tb=document.getElementById("wjObj").closest("table"), box=tb._tf; if(!box) return {none:1};
    const q=box.querySelector(".tfq"); q.value="kolhola"; q.dispatchEvent(new Event("input",{bubbles:true})); tsFilter(tb);   // a second pass (any redraw runs one) must not change the result
    const vis=tsData(tb).filter(r=>!r.classList.contains("tfh"));
    return {n: vis.length, all: tb.tBodies[0].rows.length, ok: vis.every(r=>/kolhola/i.test(r.textContent)), cnt: box.querySelector(".tfn").textContent, live: box.querySelector(".tfn").getAttribute("aria-live")}`);
  if (r.none) bad.push('no filter box on the crime places table');
  else { if (!(r.n > 0 && r.n < r.all && r.ok)) bad.push('filter did not narrow the rows: ' + JSON.stringify(r));
    if (!new RegExp('^' + r.n + '\\D').test(r.cnt) || r.live !== 'polite') bad.push('count/announcement wrong: ' + JSON.stringify(r)); }
  await t.ev('location.hash="#/skills"; return 1'); await t.sleep(800);
  const c = await t.ev(`const tb=document.getElementById("ktbl"), sel=tb._tf&&tb._tf.querySelector(".tfc"); if(!sel) return {none:1};
    const i=[...tb.tHead.rows[0].cells].findIndex(h=>/station/i.test(h.textContent)); sel.value=[...sel.options].find(o=>o.value).value; sel.dispatchEvent(new Event("input",{bubbles:true}));
    const vis=[...tb.tBodies[0].rows].filter(r=>!r.classList.contains("tfh")); return {v: sel.value, n: vis.length, all: tb.tBodies[0].rows.length, ok: vis.every(r=>r.cells[i].innerText.trim()===sel.value)}`);
  if (c.none) bad.push('no category select on the skills table');
  else if (!(c.n > 0 && c.n < c.all && c.ok)) bad.push('category select did not filter: ' + JSON.stringify(c));
  const own = await t.ev('return ["tbl","vtbl","htbl"].filter(id=>document.getElementById(id)._tf).length + (document.querySelectorAll("#tab-crime .tfilt").length>2 ? 10 : 0)');   // no orphan boxes
  if (own) bad.push('filter box added to a table that has its own search');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'quality-level-counts-mushroom-high', bug: 'B49', run: async t => {
  // player question: how to raise crop quality at max Farming. Game code: level = (skill + high/10) x (1 - SMV/200), 0..15; alcohol cuts quality
  const bad = []; const word = {'obenseuer-dashboard.html': /mushroom high/i, 'obenseuer-dashboard-uk.html': /грибний кайф/i, 'obenseuer-dashboard-fi.html': /sienihuuma/i};
  for (const pg of PAGES) {
    await t.open(pg, '#/skills', { wait: 1500 });
    await t.brk('document.querySelectorAll("#skLevel li").forEach(li=>{ if(/200/.test(li.textContent)) li.remove(); })');   // control: line gone
    const txt = await t.ev('return document.getElementById("skLevel").innerText');
    if (!/÷ ?10\b/.test(txt) || !/÷ ?200/.test(txt) || !/\b15\b/.test(txt) || !word[pg].test(txt)) bad.push(pg + ': mushroom-high level line missing');
    if (/call site|місця виклику|kutsukohtaan/.test(txt)) bad.push(pg + ': old "not traced" line still there'); }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'recipe-table-fits-1920', bug: 'B50', run: async t => {
  // UI review O6: at 1920 the recipe table was wider than its box (last header cut) and "Ingredients" sat higher than the sort headers
  const bad = []; await t.size(1920, 1080);
  for (const pg of PAGES) {
    await t.open(pg, '#/recipes', { wait: 1500 });
    await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.in{max-width:1500px!important}thead th{vertical-align:top!important}</style>")');   // control: old layout
    const r = await t.ev(`const tb=[...document.querySelectorAll("table")].find(x=>x.offsetWidth>0&&x.tHead&&x.tHead.querySelector(".thb")); const w=tb.parentElement;
      const tops=[...tb.tHead.querySelectorAll("th")].slice(0,3).map(th=>{ const n=document.createTreeWalker(th,NodeFilter.SHOW_TEXT,{acceptNode:x=>x.data.trim()?1:3}).nextNode(); const r=document.createRange(); r.selectNodeContents(n); return Math.round(r.getBoundingClientRect().top); });
      return {over: w.scrollWidth-w.clientWidth, tops}`);
    if (r.over > 1) bad.push(`${pg}: table ${r.over}px wider than its box`);
    if (Math.max(...r.tops) - Math.min(...r.tops) > 2) bad.push(`${pg}: header text tops ${r.tops}`); }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'phone-top-bar-two-rows', bug: 'B51', run: async t => {
  // UI review O1: the sticky bar took a quarter of a phone screen; buttons moved into More must still work from there
  const bad = [];
  for (const w of [375, 371, 360]) { await t.size(w, 812); await t.touch(true);
    for (const pg of PAGES) {
      await t.open(pg, '#/recipes', { wait: 1000 });
      if (pg === PAGES[2]) await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.tb-r{display:flex!important;flex:1 0 100%}</style>")');
      const r = await t.ev(`const shown=e=>e.getClientRects().length>0; const bar=[...document.querySelectorAll(".tb-r button, .tb-r .langsw>*")].filter(shown);
        const blank=bar.filter(b=>!b.innerText.trim()).map(b=>b.id), br=document.querySelector(".brand");
        document.getElementById("navMoreBtn").click();
        const menu=[...document.querySelectorAll("#navMenu [data-barbtn]")].map(b=>[b.dataset.barbtn,b.innerText.trim(),Math.round(b.getBoundingClientRect().height)]);
        const mr=document.getElementById("navMenu").getBoundingClientRect(); if(mr.left<0||mr.right>innerWidth) menu.push(["menu off the screen","",0]);
        const lost=[...document.querySelectorAll(".tb-r button")].filter(b=>!b.hidden&&b.id!=="liveBtn"&&!shown(b)&&!menu.some(m=>m[0]===b.id)).map(b=>b.id);
        document.getElementById("navMoreBtn").click();
        return {h:document.querySelector(".topbar").offsetHeight, blank, lost, menu, brand:br.scrollWidth-br.clientWidth, sq:parseFloat(getComputedStyle(br,"::before").width), ua:document.querySelector("#uaBtn .lbl").textContent, shown:[...document.querySelectorAll("#nav a")].filter(a=>!a.classList.contains("ov")).length}`);
      if (r.h > 110) bad.push(`${pg} at ${w}px: top bar ${r.h}px high`);
      if (r.blank.length) bad.push(`${pg} at ${w}px: blank buttons ${r.blank}`);
      if (r.lost.length) bad.push(`${pg} at ${w}px: not in the bar or the menu: ${r.lost}`);
      if (r.brand > 1) bad.push(`${pg} at ${w}px: name cut by ${r.brand}px`);
      if (r.sq !== 10) bad.push(`${pg} at ${w}px: brand square ${r.sq}px wide`);
      if (r.menu.find(m => m[0] === 'uaBtn')?.[1].toLowerCase() !== r.ua.toLowerCase()) bad.push(`${pg}: More does not call the mod "${r.ua}"`);
      if (r.shown < 1) bad.push(`${pg} at ${w}px: no tab in the bar`);
      for (const [id, txt, h] of r.menu) if (!txt || h < 44) bad.push(`${pg} menu ${id}: "${txt}" ${h}px`); } }
  await t.open(undefined, '#/recipes', { wait: 900 });
  const act = await t.ev(`const go=id=>{ document.getElementById("navMoreBtn").click(); const b=document.querySelector('[data-barbtn="'+id+'"]'); if(!b) return false; b.click(); return true; };
    const a=document.documentElement.dataset.theme, ok=go("themeBtn"), b=document.documentElement.dataset.theme; go("uaBtn"); return {ok, theme:a!==b, ua:document.getElementById("uaDlg").open, menu:document.getElementById("navMenu").hidden}`);
  if (!act.ok || !act.theme) bad.push('theme entry in More does nothing'); if (!act.ua) bad.push('UA mod entry in More does not open it'); if (!act.menu) bad.push('More stays open');
  await t.open(undefined, '#/survival', { wait: 900 });   // the section jump must stop below the bar
  const top = await t.ev(`document.getElementById("fabSec").click(); const b=[...document.querySelectorAll("[data-fabgo]")][2], h=document.getElementById(b.dataset.fabgo); b.click(); await new Promise(r=>setTimeout(r,1500)); return h.getBoundingClientRect().top-document.querySelector(".topbar").getBoundingClientRect().bottom`);
  if (top < 0 || top > 40) bad.push(`section jump: heading ${Math.round(top)}px from the bar`);
  await t.open(undefined, '#/recipes', { wait: 900 });
  await t.ev('document.getElementById("navMoreBtn").click(); return 1'); await t.size(390, 812);
  if (!(await t.ev('document.getElementById("navMenu").contains(document.activeElement)'))) bad.push('turning the phone takes the keyboard focus out of the open menu');
  const kept = await t.ev('document.querySelectorAll("#navMenu [data-barbtn]").length'); if (kept < 2) bad.push(`turning the phone with More open leaves ${kept} button entries`);
  const gear = await t.ev('["setBtnTop","helpBtn"].map(i=>getComputedStyle(document.getElementById(i)).fontSize)'); if (gear[0] !== gear[1]) bad.push('icon sizes differ: ' + gear);
  for (const [w, st] of [[375, 'wait'], [360, 'ok'], [320, 'off']]) { await t.size(w, 812);
    const o = await t.ev(`document.getElementById("liveBtn").dataset.st="${st}"; const b=document.querySelector(".brand"), z=parseFloat(getComputedStyle(b).fontSize); return z?b.scrollWidth-b.clientWidth:0`); if (o > 1) bad.push(`name cut by ${o}px at ${w}px, Live ${st}`); }
  await t.touch(false);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'phone-labels-readable', bug: 'B52', run: async t => {
  // UI review O3: drawing labels were 4-8 px on phones; long card labels ran into the next line
  const bad = [];
  for (const [pg, w] of [[PAGES[0], 360], [PAGES[1], 481], [PAGES[2], 375]]) { await t.size(w, 812);
    await t.open(pg, '#/tenement', { wait: 1200 });
    if (pg === PAGES[2]) await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.bpband text{font-size:26px!important}.bpic .lvtag{transform:none!important}table.cards td::before{float:none!important;position:absolute;left:0;top:6px;margin:0!important;width:35%!important}</style>")');
    for (const v of ['front', 'apt', 'first', 'base', 'roof', 'yard']) {
      const o = await t.ev(`document.querySelector('#bpTabs [data-bpv="${v}"]').click(); const st=document.getElementById("bpStage").getBoundingClientRect(), out=[];
        const T=[...document.querySelectorAll("#bpSvg text")].filter(x=>x.getClientRects().length).map(x=>[x,x.getBoundingClientRect()]);
        for(const [x,r] of T){ const px=parseFloat(getComputedStyle(x).fontSize)*x.getScreenCTM().a; if(px<11) out.push(x.textContent+" "+px.toFixed(1)+"px"); if(r.left<st.left-1||r.right>st.right+1||r.bottom>st.bottom+1) out.push(x.textContent+" outside the drawing"); }
        const P=[...T.filter(([x])=>x.closest(".bpband")).map(([,r])=>r), ...[...document.querySelectorAll("#bpSvg .lvpill")].map(x=>x.getBoundingClientRect())];
        for(let i=0;i<P.length;i++) for(let j=i+1;j<P.length;j++) if(Math.min(P[i].right,P[j].right)-Math.max(P[i].left,P[j].left)>1&&Math.min(P[i].bottom,P[j].bottom)-Math.max(P[i].top,P[j].top)>1) out.push("labels overlap");
        for(const p of document.querySelectorAll("#bpSvg .lvpill")) for(const c of document.querySelectorAll("#bpSvg .bpic circle")){ if(p.closest(".bpic")===c.closest(".bpic")) continue; const a=p.getBoundingClientRect(), b=c.getBoundingClientRect(); if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1) out.push(p.closest(".bpic").dataset.bpi+" level under "+c.closest(".bpic").dataset.bpi); }
        return [...new Set(out)].slice(0,3)`);
      if (o.length) bad.push(`${pg} ${v}: ${o.join(', ')}`); }
    for (const h of ['#/survival', '#/tenement', '#/money']) {
      await t.ev(`location.hash="${h}"; return 1`); await t.sleep(700);
      const o = await t.ev(`const out=[]; for(const td of document.querySelectorAll("table.cards td")){ if(!td.offsetHeight) continue; const c=getComputedStyle(td,"::before"); if(!c.content||c.content==="none"||!td.dataset.l) continue;
          const lh=parseFloat(c.lineHeight), w=parseFloat(c.width), s=document.createElement("span"); s.textContent=td.dataset.l; s.style.cssText="position:absolute;visibility:hidden;display:block;width:"+w+"px;font:"+c.font+";text-transform:"+c.textTransform+";letter-spacing:"+c.letterSpacing;
          document.body.append(s); const need=s.offsetHeight; s.remove(); if(need>td.clientHeight) out.push(td.dataset.l+" "+need+">"+td.clientHeight); }
        return [...new Set(out)].slice(0,3)`);
      if (o.length) bad.push(`${pg} ${h}: label taller than its row: ${o.join(', ')}`); } }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'item-map-labels-apart', bug: 'B53', run: async t => {
  // UI review O4: shop names on the item map were drawn over each other; every dot must stay
  await t.size(375, 812); await t.open(undefined, '#/i/10620', { wait: 2500 });
  await t.brk('const l=olMap.getLayers().getArray().find(l=>l.getDeclutter&&l.getSource().getFeatures); l.declutter_=false; l.changed(); await new Promise(r=>setTimeout(r,400))');
  const r = await t.ev(`const lay=olMap.getLayers().getArray().find(l=>l.getSource().getFeatures); const c=document.createElement("canvas").getContext("2d"); c.font="12px system-ui,sans-serif";
    let tree=null; olMap.once("postrender",e=>{ tree=e.frameState.declutter||e.frameState.declutterTree; }); olMap.renderSync();
    const t0=tree&&(tree.all?tree:Object.values(tree)[0]), all=t0&&t0.all().map(b=>[b.minX,b.minY,b.maxX,b.maxY]);
    const F=lay.getSource().getFeatures(), L=F.map(f=>{ const p=olMap.getPixelFromCoordinate(f.getGeometry().getCoordinates()), w=c.measureText(f.getStyle().getText().getText()).width/2; return [p[0]-w,p[1]-22,p[0]+w,p[1]-10]; }), drawn=all||L;   // no label tree: every name is drawn
    const hits=B=>{ let n=0; for(let i=0;i<B.length;i++) for(let j=i+1;j<B.length;j++) if(Math.min(B[i][2],B[j][2])>Math.max(B[i][0],B[j][0])&&Math.min(B[i][3],B[j][3])>Math.max(B[i][1],B[j][1])) n++; return n; };
    return {n:F.length, would:hits(L), drawn:drawn.length, over:hits(drawn), dots:F.every(f=>f.getStyle().getImage().getDeclutterMode()==="none")}`);
  t.ok(r.would > 0, 'test item no longer has colliding names, pick another: ' + JSON.stringify(r));
  t.ok(r.drawn > 0 && r.drawn < r.n && r.over === 0, 'names collide: ' + JSON.stringify(r));
  t.ok(r.dots, 'dots can disappear with their names'); } },

{ name: 'live-banner-beside-item', bug: 'B54', run: async t => {
  // UI review O5: the open item panel covered the end of the Live banner
  const bad = [];
  for (const w of [1280, 1366, 1920]) { await t.size(w, 768);
    for (const pg of PAGES) { await t.open(pg, '#/i/10620', { wait: 1200 });
      await t.ev('document.getElementById("livePromo").hidden=false; return 1');
      if (pg === PAGES[2]) await t.brk('document.getElementById("livePromo").style.margin="8px auto 0"; document.getElementById("livePromo").style.width="calc(100% - 40px)"');
      const r = await t.ev(`const p=document.getElementById("livePromo"), d=document.getElementById("detail").getBoundingClientRect(), R=p.getBoundingClientRect(); return {split:document.body.classList.contains("split"), over:Math.round(R.right-d.left), w:R.width, in:[...p.children].every(e=>e.getBoundingClientRect().right<=R.right+1)}`);
      if (!r.split) bad.push(`${pg} at ${w}px: panel not beside the page`); else if (r.over > 0 || r.w < 200 || !r.in) bad.push(`${pg} at ${w}px: ${JSON.stringify(r)}`); } }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'hours-day-clears-header-sort', bug: 'B47', run: async t => {
  // picking a day or time sets the page's own order (open soonest first), so it clears a header sort; the search keeps it
  const bad = [];
  await t.open(undefined, '#/hours', { wait: 1500 });
  await t.brk('tsClear=function(){}');   // control: switch keeps the header sort
  await t.ev('document.querySelector("#htbl thead th").click(); return 1'); await t.sleep(200);
  await t.ev('const q=document.getElementById("hq"); q.value="a"; q.dispatchEvent(new Event("input",{bubbles:true})); return 1'); await t.sleep(500);
  if ((await t.ev('return document.querySelector("#htbl thead th").getAttribute("aria-sort")')) === 'none') bad.push('search dropped the header sort');
  await t.ev('const d=document.getElementById("hDay"); d.value=String((+d.value+1)%7); d.dispatchEvent(new Event("change",{bubbles:true})); return 1'); await t.sleep(600);
  const r = await t.ev('return [...document.querySelectorAll("#htbl thead th")].map(h=>h.getAttribute("aria-sort")).filter(x=>x&&x!=="none")');
  if (r.length) bad.push('day switch kept the header sort: ' + r);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'every-tab-after-fresh-load', bug: 'B31', timeout: 180000, run: async t => {
  // lesson: test the state after a fresh load. The app renders the remembered tab at start-up even when a link opens
  // another one; a tab drawn while hidden must still show its content when the user opens it.
  const bad = [];
  await t.open(undefined, '#/recipes', { wait: 800 });
  const tabs = await t.ev('return TABS');
  for (const tab of tabs) {
    const start = tab === 'recipes' ? 'quests' : 'recipes';
    await t.ev(`localStorage.setItem("ob-tab", JSON.stringify(${JSON.stringify(tab)})); location.hash="#/${start}"; return 1`);
    await t.reload(1200);
    if (tab === 'map') await t.brk('dirtyTabs.delete("map")');   // control: the old bug, a hidden map marked as drawn
    await t.ev(`location.hash="#/${tab}"; return 1`); await t.sleep(tab === 'map' ? 2500 : 900);
    const r = await t.ev(`const el=document.getElementById("tab-"+${JSON.stringify(tab)}); return {vis:!!el&&!el.hidden&&el.getBoundingClientRect().height>100, len:el?el.innerText.trim().length:0, map:${JSON.stringify(tab)}!=="map"||(!!gmMap&&gmMap.getLayers().getLength()>0)}`);
    if (!r.vis || r.len < 80 || !r.map) bad.push(`${tab} (last used before load) looks empty: ${JSON.stringify(r)}`);
  }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'no-duplicate-names', bug: 'B33', run: async t => {
  // lesson: in one big script a second "function x" silently replaces the first. Top-level functions and column-0 const/let must be unique.
  const page = [path.join(HERE, '..', 'obenseuer-dashboard.html'), path.join(HERE, '..', '..', 'obenseuer-dashboard.html')].find(p => fs.existsSync(p));
  let src = [...fs.readFileSync(page, 'utf8').matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)].map(m => m[1]).join('\n');
  await t.brk('1'); if (t.control) src += '\nfunction gmDraw(){}';   // control: plant a second definition
  const seen = new Map(), dup = [];
  for (const m of src.matchAll(/^(?:async\s+)?function\s+([\w$]+)\s*\(|^(?:const|let|var)\s+([\w$]+)\s*=/gm)) { const n = m[1] || m[2]; if (seen.has(n)) dup.push(n); seen.set(n, 1); }
  t.ok(seen.size > 100, 'parser found too few names: ' + seen.size);
  t.ok(!dup.length, 'defined twice: ' + [...new Set(dup)].join(', ')); } },

{ name: 'works-without-storage', bug: 'B34', timeout: 120000, run: async t => {
  // lesson: the page must still work when the browser blocks saved data (private modes, strict settings)
  await t.preload('(()=>{ const no=()=>{ throw new DOMException("blocked","SecurityError"); }; for (const k of ["getItem","setItem","removeItem","clear","key"]) Storage.prototype[k]=no; })()');
  const bad = [];
  for (const h of ['#/recipes', '#/map', '#/quests', '#/traders']) {
    await t.open(undefined, h, { wait: 1500, fresh: true });   // fresh: the helper's own storage writes would throw here
    const r = await t.ev(`const el=document.getElementById("tab-"+location.hash.split("/")[1]); return {len: el ? el.innerText.trim().length : 0, rows: ${rows}}`);
    if (r.len < 80) bad.push(h + ' empty with storage blocked');
  }
  await t.ev('location.hash="#/recipes"; return 1'); await t.sleep(600);
  await t.brk('document.getElementById("tab-recipes").innerHTML=""');   // control: the page failing to draw
  const n = await t.ev(`return document.getElementById("tab-recipes").innerText.trim().length`);
  if (n < 80) bad.push('recipes empty');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'no-tour-on-shared-link', bug: 'B35', run: async t => {
  // lesson: someone who opens a shared link wants that content, not a tour on top of it; a plain visit still gets the tour
  const bad = [], tourOn = 'return !document.getElementById("tipBox").hidden';
  const fresh = 'localStorage.setItem("ob-langpick",\'"en"\'); localStorage.removeItem("ob-tipsoff"); localStorage.removeItem("ob-tipsdone"); return 1';
  await t.open(undefined, '#/recipes', { wait: 300 }); await t.ev(fresh);
  await t.nav(t.BASE + '/obenseuer-dashboard.html?v=1#/traders'); await t.sleep(1800);
  await t.brk('tipRun()');   // control: the old start-up behaviour on the shared link
  if (await t.ev(tourOn)) bad.push('tour opened over a shared link to #/traders');
  await t.ev(fresh); await t.nav(t.BASE + '/obenseuer-dashboard.html?v=2#/i/10620'); await t.sleep(1800);
  if (await t.ev(tourOn)) bad.push('tour opened over a shared item link');
  await t.ev(fresh); await t.nav(t.BASE + '/obenseuer-dashboard.html?v=3'); await t.sleep(1800);
  if (!(await t.ev(tourOn))) bad.push('plain visit: tour did not start');
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'language-switch-during-tour', bug: 'B36', run: async t => {
  // lesson: a language switch must cover the tour too; test by switching while a tip is open
  const bad = [];
  await t.open(undefined, '#/recipes', { wait: 300 });
  await t.ev('localStorage.setItem("ob-langpick",\'"en"\'); localStorage.removeItem("ob-tipsoff"); localStorage.removeItem("ob-tipsdone"); return 1');
  await t.nav(t.BASE + '/obenseuer-dashboard.html?v=4'); await t.sleep(1800);
  t.ok(await t.ev('return !document.getElementById("tipBox").hidden'), 'setup: the tour should be open');
  const en = await t.ev('return document.getElementById("tipBox").innerText');
  await t.ev('document.querySelector(\'.langsw a[href*="-uk"]\').click(); return 1'); await t.sleep(2500);
  const r = await t.ev('const b=document.getElementById("tipBox"); return {uk: document.documentElement.lang, open: !b.hidden, txt: b.innerText}');
  if (!/^uk/.test(r.uk)) bad.push('did not switch to UA: ' + r.uk);
  await t.brk(`const b=document.getElementById("tipBox"); b.hidden=false; b.textContent=${JSON.stringify(en)}`);   // control: an English tip left on the UA page
  const r2 = await t.ev('const b=document.getElementById("tipBox"); return {open: !b.hidden, txt: b.innerText}');
  if (r2.open && !/[а-яіїєґ]/i.test(r2.txt)) bad.push('tour on the UA page is not in Ukrainian: ' + r2.txt.slice(0, 60));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'live-connection-states', bug: 'B37', run: async t => {
  // lesson: every loading state ends and a lost connection never looks like live data. Connected -> game paused -> game closed.
  const bad = [];
  await t.open(undefined, '#/map', { wait: 1500 });
  await t.ev(`window.__lv={mode:"ok",real:1}; const of=window.fetch; window.fetch=function(u,o){ if(String(u).includes("/live")){ if(__lv.mode==="down") return Promise.reject(new TypeError("Failed to fetch")); if(__lv.mode==="ok") __lv.real++;
      return Promise.resolve(new Response(JSON.stringify({ok:true,scene:"Open Sewer Bazaar",idx:-1,pos:[-30,0,18],yaw:90,time:{h:6,m:30,day:9,wd:1,dn:"Tuesday"},run:5,real:__lv.real})));} return of.apply(this,arguments); };
    LIV.on=true; store("lvFold",false); return 1`);
  await t.sleep(2500);
  const hud = () => t.ev('return document.getElementById("liveHud").innerText');
  let h = await hud(); if (!/Tuesday/.test(h)) bad.push('connected: no game data shown: ' + h.slice(0, 80));
  await t.ev('__lv.mode="paused"; LIV.realAt=Date.now()-7000; return 1'); await t.sleep(1600);
  h = await hud(); if (!/paused/i.test(h)) bad.push('paused game not shown as paused: ' + h.slice(0, 80));
  await t.ev('__lv.mode="down"; return 1'); await t.sleep(2200);
  await t.brk('lvApply=function(){}; document.getElementById("liveHud").innerText="Tuesday 06:30 · Open Sewer Bazaar"');   // control: the panel keeps showing old data
  h = await hud();
  if (/Tuesday/.test(h) || !/Looking for the game/i.test(h)) bad.push('game closed but the panel still shows: ' + h.slice(0, 80));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'touch-targets-44', bug: 'B38', timeout: 180000, run: async t => {
  // lesson: on touch screens every control is at least 44 x 44 px (inline text links in sentences and table cells excepted)
  const probe = `const out=[]; for(const e of document.querySelectorAll("button, a.btn, .topbar a, #nav a, input:not([type=hidden]), select, label.toggle, [role=tab], summary")){
      if(!e.getClientRects().length || e.closest("dialog:not([open]), [hidden], td, p, li.lvdim, .tipbox") || e.closest("svg")) continue; /* svg: drawing icons (blueprint, map) have a list with the same actions */ const r=e.getBoundingClientRect(), c=getComputedStyle(e);
      if(c.visibility==="hidden"||c.display==="none"||r.width===0) continue;
      const lab=e.closest("label"), R=lab?lab.getBoundingClientRect():r;   // a checkbox inside a label: the label is the target
      if(Math.round(R.height)<44 || Math.round(R.width)<44) out.push((e.id||e.className||e.outerHTML.slice(0,60)).toString().slice(0,60)+" "+Math.round(R.width)+"x"+Math.round(R.height)); }
    const vis=[...document.querySelectorAll(".topbar a, .topbar button")].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden").map(e=>[e,e.getBoundingClientRect()]).filter(([,r])=>r.width);
    for(let i=0;i<vis.length;i++) for(let j=i+1;j<vis.length;j++){ const [a,A]=vis[i],[b,B]=vis[j]; if(a.contains(b)||b.contains(a)) continue; const ox=Math.min(A.right,B.right)-Math.max(A.left,B.left), oy=Math.min(A.bottom,B.bottom)-Math.max(A.top,B.top); if(ox>2&&oy>2) out.push("overlap: "+(a.textContent.trim()||a.id).slice(0,12)+" / "+(b.textContent.trim()||b.id).slice(0,12)); }
    for(const [e] of vis) if(e.scrollWidth>e.clientWidth+2) out.push("text spills: "+e.textContent.trim().slice(0,12)+" "+e.clientWidth+"<"+e.scrollWidth);
    return [...new Set(out)]`;
  const bad = [];
  await t.size(375); await t.touch(true);
  for (const h of ['#/recipes', '#/map', '#/traders', '#/quests', '#/tenement']) {
    await t.open(undefined, h, { wait: 1300 }); const o = await t.ev(probe); if (o.length) bad.push(`${h}: ${o.length} small: ${o.slice(0, 6).join(', ')}`);
    const sw = await t.ev('document.documentElement.scrollWidth'); if (sw > 376) bad.push(`${h} wider than the phone: ${sw}px`); }
  await t.brk('const b=document.getElementById("gsBtn"); for (const k of ["min-height","height","min-width","width"]) b.style.setProperty(k,"20px","important")');
  const o = await t.ev(probe); if (o.length) bad.push('after load: ' + o[0]);
  await t.touch(false);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'changelog-new-dot', bug: 'B39', run: async t => {
  // lesson: tell returning users what is new, once. First visit: no dot. Older version seen: dot on About; opening About marks the new entries and clears the dot.
  const bad = [];
  await t.open(undefined, '#/recipes', { wait: 1200 });
  const v = await t.ev('return D.changelog.map(c=>c.version)');
  if (await t.ev('return !!document.querySelector("#t-about .lnew")')) bad.push('first visit shows a New dot');
  await t.ev(`localStorage.setItem("ob-clogseen", JSON.stringify(${JSON.stringify(v[2])})); return 1`); await t.reload(1200);
  await t.brk('document.querySelectorAll("#t-about .lnew").forEach(e=>e.remove())');   // control: no dot
  if (!(await t.ev('return !!document.querySelector("#t-about .lnew")'))) bad.push('no New dot after an update');
  await t.ev('location.hash="#/about"; return 1'); await t.sleep(800);
  const marked = await t.ev('return document.querySelectorAll("#aboutLog .clog h4 .lnew").length');
  if (marked !== 2) bad.push(`expected 2 entries marked new, got ${marked}`);
  await t.sleep(1800);
  const r = await t.ev('return {dot: !!document.querySelector("#t-about .lnew"), seen: JSON.parse(localStorage.getItem("ob-clogseen"))}');
  if (r.dot || r.seen !== v[0]) bad.push('opening About did not clear the dot: ' + JSON.stringify(r));
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'craft-list-prints', bug: 'B40', run: async t => {
  // lesson: a list people take away gets a print layout. With the craft list open, printing shows only the list, dark on white.
  const bad = [];
  await t.open(undefined, '#/recipes', { wait: 900 });
  await t.ev('const o={}; R.slice(0,3).forEach(r=>o[r.id]=2); localStorage.setItem("ob-clist", JSON.stringify(o)); return 1'); await t.reload(1200);
  await t.ev('document.getElementById("clBtn").click(); return 1'); await t.sleep(500);
  if (!(await t.ev('return !!document.getElementById("clPrint")'))) bad.push('no print button in the craft list');
  await t.media('print');
  await t.brk('document.head.insertAdjacentHTML("beforeend","<style>@media print{#clDlg.sheet[open]{display:none!important}}</style>")');   // control: the old print rule
  const r = await t.ev(`const d=document.getElementById("clDlg"), rows=[...d.querySelectorAll(".cltbl tbody tr")].filter(x=>x.getBoundingClientRect().height>0);
    const main=document.querySelector("main"); const c=getComputedStyle(d.querySelector(".cltbl td")||d);
    return {rows: rows.length, mainShown: getComputedStyle(main).display!=="none", color: c.color, bg: getComputedStyle(d).backgroundColor}`);
  await t.media('');
  if (r.rows < 3) bad.push('craft list rows not printed: ' + r.rows);
  if (r.mainShown) bad.push('the page behind the list is printed too');
  if (r.color !== 'rgb(0, 0, 0)' || !/255, 255, 255/.test(r.bg)) bad.push(`not dark on white: ${r.color} on ${r.bg}`);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'visitor-count-per-language', bug: 'B42', run: async t => {
  // one hit per page load to lang-<code>; never in tests, never on localhost, and a failing counter never breaks the page
  const bad = [];
  await t.preload('window.__hits=[]; const __f=window.fetch; window.fetch=function(u,o){ if(String(u).includes("abacus")){ __hits.push(String(u)); return Promise.reject(new TypeError("counter down")); } return __f.apply(this,arguments); }');
  await t.open(undefined, '#/recipes', { wait: 800 });
  if (await t.ev('return __hits.length')) bad.push('counted a test/localhost visit');
  // the published-site path: allow it explicitly here, then the counter must send exactly one hit for this language
  for (const [pg, lang] of [['obenseuer-dashboard.html', 'en'], ['obenseuer-dashboard-uk.html', 'uk'], ['obenseuer-dashboard-fi.html', 'fi']]) {
    await t.open(pg, '#/recipes', { wait: 600 });
    await t.brk('countVisit=function(){ return false; }');   // control: counter removed
    const r = await t.ev('window.__noCount=0; window.__countForce=1; __hits.length=0; const ok=countVisit(); return {ok, hits:[...__hits]}');
    if (!r.hits.length || !r.hits[0].endsWith('/obenseuer-dash/lang-' + lang)) bad.push(`${pg}: expected one hit to lang-${lang}, got ${JSON.stringify(r.hits)}`);
    await t.sleep(300);
    if (!(await t.ev('return document.getElementById("tab-recipes").innerText.trim().length>80'))) bad.push(pg + ': page broken after counter failure');
  }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'ui-page-width', run: async t => {
  const bad = [];
  for (const w of [1920, 1366, 640, 480, 375]) { await t.size(w);   // 640/480: a 1280/960 screen at 200 % zoom
    for (const h of ['#/recipes', '#/tenement', '#/survival', '#/traders', '#/i/10620']) {
      await t.open(undefined, h, { wait: 1100 }); await t.shot(`w${w}-${h.replace(/[#/]/g, '_')}`);
      const sw = await t.ev('document.documentElement.scrollWidth'); if (sw > w + 1) bad.push(`${h} at ${w}px is ${sw}px wide`); } }
  await t.size(375); await t.open(undefined, '#/recipes');
  await t.brk('document.body.insertAdjacentHTML("beforeend","<div style=\\"width:2000px;height:2px\\"></div>")');
  const sw = await t.ev('document.documentElement.scrollWidth'); if (sw > 376) bad.push(`#/recipes control check ${sw}px`);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'ui-fixed-overlap', run: async t => {
  const bad = [];
  const probe = `scrollTo(0, document.documentElement.scrollHeight); await new Promise(r=>setTimeout(r,250));
    const fx=[...document.querySelectorAll("body *")].filter(e=>{ const c=getComputedStyle(e); return (c.position==="fixed"||c.position==="sticky")&&e.getClientRects().length&&c.display!=="none"&&c.visibility!=="hidden"&&!e.closest(".topbar,thead,dialog:not(.lpbar),.dmap,#rmap,td"); });
    const R=fx.map(e=>[e,e.getBoundingClientRect()]).filter(([,r])=>r.width&&r.height&&r.top>innerHeight*0.5);
    const out=[]; const tgt=[...document.querySelectorAll("main a, main button, main input, main select, main p, main li, footer *")].filter(e=>{ const r=e.getBoundingClientRect(); return r.width&&r.height&&r.bottom<=innerHeight&&r.top>innerHeight-260&&!fx.some(f=>f.contains(e)); });
    for(const e of tgt){ const r=e.getBoundingClientRect(); const x=r.left+r.width/2, y=r.top+r.height/2, top=document.elementFromPoint(x,y); const f=R.find(([f])=>f.contains(top)); if(f) out.push((e.id||e.tagName)+" under "+(f[0].id||f[0].className)); }
    return out.slice(0,3)`;
  for (const w of [1920, 1366, 640, 480, 375]) { await t.size(w);
    for (const h of ['#/recipes', '#/tenement', '#/survival']) { await t.open(undefined, h, { wait: 1100 });
      if (h === '#/tenement') { await t.ev('document.querySelector("[data-bpk]").click(); return 1'); await t.sleep(300); }
      const o = await t.ev(probe); if (o.length) bad.push(`${h} at ${w}px: ${o.join(', ')}`); } }
  await t.size(1366); await t.open(undefined, '#/survival', { wait: 1100 });
  await t.brk('const f=document.querySelector(".fab"); f.style.cssText="position:fixed;left:0;right:0;bottom:0;height:300px;background:#000;z-index:99"');
  const o = await t.ev(probe); if (o.length) bad.push('control: ' + o[0]);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'ui-contrast', run: async t => {
  const bad = [];
  const probe = `const lum=c=>{ let m=c.match(/[\\d.]+/g).map(Number); if(c.startsWith("color(")) m=[m[0]*255,m[1]*255,m[2]*255,m[3]]; const f=v=>{ v/=255; return v<=0.03928?v/12.92:((v+0.055)/1.055)**2.4; }; return [0.2126*f(m[0])+0.7152*f(m[1])+0.0722*f(m[2]), m[3]??1]; };
    const bgOf=e=>{ for(let x=e;x;x=x.parentElement){ const c=getComputedStyle(x).backgroundColor; const m=c.match(/[\\d.]+/g); if(m&&(m[3]===undefined||+m[3]>0.5)) return c; } return "rgb(255,255,255)"; };
    const out=[]; const els=[...document.querySelectorAll("main .ok, main .no, main .muted, main .note, main a.lnk, main button, main td, main .badge, main label, footer, .topbar a, .topbar button, .livehud div, .livehud a, .livehud span, .gmbar button, .gmbar a")].filter(e=>e.offsetParent&&e.textContent.trim()).slice(0,400);
    for(const e of els){ const cs=getComputedStyle(e); if(+cs.opacity<1) continue; const [a]=lum(cs.color), [b]=lum(bgOf(e)); const r=(Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
      const big=parseFloat(cs.fontSize)>=24||(parseFloat(cs.fontSize)>=18.6&&+cs.fontWeight>=700); if(r<(big?3:4.5)) out.push((e.className||e.tagName)+" "+r.toFixed(2)+" ("+cs.color+" on "+bgOf(e)+"): "+e.textContent.trim().slice(0,20)); }
    return [...new Set(out)].slice(0,4)`;
  for (const th of ['dark', 'light']) {
    await t.open(undefined, '#/recipes'); await t.ev(`localStorage.setItem("ob-theme",'"${th}"'); localStorage.setItem("ob-rdone",'{"0":true}'); localStorage.setItem("ob-rplan",'{"1":true}'); return 1`);
    for (const h of ['#/recipes', '#/survival', '#/tenement', '#/traders', '#/quests', '#/map', '#/money']) { await t.open(undefined, h, { wait: 1100 });
      if (h === '#/map') { await t.ev(`LIV.on=true; LIV.ok=true; LIV.stale=false; LIV.d={ok:true,scene:"Open Sewer Bazaar",idx:-1,pos:[-30,0,18],yaw:90,time:{h:6,m:30,day:9,wd:1,dn:"Tuesday"},run:5,real:1}; LIV.where=null; lvApply(); store("lvFold",false); lvHud(); return 1`); await t.sleep(300); }
      const o = await t.ev(probe); if (o.length) bad.push(`${th} ${h}: ${o.join(' | ')}`); } }
  await t.brk('document.head.insertAdjacentHTML("beforeend","<style>main .muted,main .note{color:#777!important}main td{color:#666!important}</style>")');
  const o = await t.ev(probe); if (o.length && t.control) bad.push('control: ' + o[0]);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'small-phone-page-width', bug: 'B55', timeout: 90000, run: async t => {
  // UI review O8: number fields, a long select, a long formula word and long help terms made some pages wider than a 320 px screen
  const bad = [];
  await t.touch(true); await t.size(320, 640);
  for (const pg of PAGES) {
    await t.open(pg, '#/recipes', { wait: 900 });
    if (pg === PAGES[2]) await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.toolbar .toggle{max-width:none!important}.toolbar .toggle input[type=number]{min-width:auto!important}.ref li{overflow-wrap:normal!important}.hcard dl{grid-template-columns:max-content 1fr!important}</style>")');
    for (const h of [...await t.ev('[...document.querySelectorAll("#nav a")].map(a=>a.getAttribute("href"))'), '#/help/general']) {
      await t.ev(`location.hash=${JSON.stringify(h)}; return 1`); await t.sleep(500);
      const sw = await t.ev('document.documentElement.scrollWidth'); if (sw > 321) bad.push(`${pg} ${h}: ${sw}px wide`); } }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'mid-width-top-bar', bug: 'B56', timeout: 120000, run: async t => {
  // UI review O9: between phone and desktop width the bar buttons overlapped and widened the page; fullest state: longest tab open, Live on, install offered
  const bad = [];
  await t.touch(true);
  for (const w of [761, 800, 900, 1023, 1024]) { await t.size(w);
    for (const pg of PAGES) {
      await t.open(pg, '#/about', { wait: 900 });
      if (pg === PAGES[1]) await t.brk('document.head.insertAdjacentHTML("beforeend","<style>.tb-r #uaBtn,.tb-r #themeBtn{display:inline-flex!important}.tb-in{gap:16px!important}</style>")');
      await t.ev('const l=document.getElementById("liveBtn"); l.dataset.st="ok"; document.getElementById("liveNew").hidden=false; document.getElementById("instBtn").hidden=false; return 1'); await t.sleep(300);
      const r = await t.ev(`const shown=e=>e.getClientRects().length>0, nm=e=>e.id||e.textContent.trim(), v=[...document.querySelectorAll(".topbar a,.topbar button,.topbar b")].filter(shown), hit=[];
        v.forEach((a,i)=>v.slice(i+1).forEach(b=>{ if(a.contains(b)||b.contains(a)) return; const p=a.getBoundingClientRect(), q=b.getBoundingClientRect();
          if(Math.min(p.right,q.right)-Math.max(p.left,q.left)>1&&Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top)>1) hit.push(nm(a)+" over "+nm(b)); }));
        const sw=document.documentElement.scrollWidth; document.getElementById("navMoreBtn").click();
        const menu=[...document.querySelectorAll("#navMenu [data-barbtn]")].map(b=>b.dataset.barbtn), both=menu.filter(id=>shown(document.getElementById(id)));
        const lost=[...document.querySelectorAll(".tb-r button")].filter(b=>!b.hidden&&!shown(b)&&!menu.includes(b.id)).map(b=>b.id);
        return {sw, hit, both, lost}`);
      if (r.sw > w + 1) bad.push(`${pg} at ${w}px: ${r.sw}px wide`);
      if (r.hit.length) bad.push(`${pg} at ${w}px: ${r.hit.join(', ')}`);
      if (r.lost.length) bad.push(`${pg} at ${w}px: not in the bar or the menu: ${r.lost}`);
      if (r.both.length) bad.push(`${pg} at ${w}px: in the bar and the menu: ${r.both}`); } }
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'help-links-scroll', bug: 'B57', timeout: 90000, run: async t => {
  // help cards shared their ids with the hidden page headings, so "?" and the Guide links scrolled nowhere
  const bad = [];
  const at = id => t.ev(`const a=document.querySelector("#tab-help .hcard#${id}"); if(!a) return "no card"; const r=a.getBoundingClientRect(), gap=Math.round(r.top-document.querySelector(".topbar").getBoundingClientRect().bottom);
    const end=scrollY+innerHeight>=document.documentElement.scrollHeight-2; return gap>=0&&(gap<=40||(end&&r.top<innerHeight-60)) ? "" : gap+"px from the bar"`);
  for (const w of [375, 1366]) { await t.touch(w < 760); await t.size(w, 812);
    for (const pg of PAGES) {
      await t.open(pg, '#/tenement', { wait: 900 });
      await t.brk('document.querySelectorAll("#tab-help .hcard").forEach(a=>{ const h=document.createElement("h2"); h.id=a.id; h.hidden=true; document.body.prepend(h); })');
      await t.ev('document.getElementById("helpBtn").click(); return 1'); await t.sleep(400);
      let r = await at('help-tenement'); if (r) bad.push(`${pg} at ${w}px, "?" on Tenement: ${r}`);
      const links = await t.ev('[...document.querySelectorAll("#tab-help .hpick a[href^=\\"#/help/\\"]")].map(a=>a.getAttribute("href"))');
      if (links.length !== 13) bad.push(`${pg}: ${links.length} Guide links`);
      for (const h of links) { await t.ev(`scrollTo(0,0); document.querySelector('#tab-help .hpick a[href="${h}"]').click(); return 1`); await t.sleep(250);
        r = await at('help-' + h.slice(7)); if (r) bad.push(`${pg} at ${w}px, ${h}: ${r}`); } } }
  await t.open(undefined, '#/help/crime', { wait: 1400 });   // opened directly from a saved link
  const r = await at('help-crime'); if (r) bad.push('direct link: ' + r);
  const dup = await t.ev('[...document.querySelectorAll("main [id]")].map(e=>e.id).filter((x,i,a)=>a.indexOf(x)!==i)'); if (dup.length) bad.push('ids used twice: ' + dup);
  t.ok(!bad.length, bad.join('; ')); } },

{ name: 'repo-hygiene', run: async t => {
  const list = [path.join(HERE, '..', 'qa', 'forbidden.txt'), path.join(HERE, '..', '..', 'obenseuer', 'qa', 'forbidden.txt')].find(p => fs.existsSync(p));
  if (!list) return { skip: 'forbidden-word list is local only (qa/forbidden.txt)' };
  const words = fs.readFileSync(list, 'utf8').split(/\r?\n/).map(s => s.trim()).filter(s => s && !s.startsWith('#'));
  const root = [path.join(HERE, '..'), path.join(HERE, '..', '..')].find(p => fs.existsSync(path.join(p, 'obenseuer-dashboard.html')));
  const tools = path.join(HERE, '..', 'tools');
  // working copy: only the tool files that are published (the repo copy sits in ../../publish/obenseuer-dashboard)
  const pub = [path.join(HERE, '..', '..', 'publish', 'obenseuer-dashboard', 'tools')].find(p => fs.existsSync(p));
  const files = [...['obenseuer-dashboard.html', 'obenseuer-dashboard-uk.html', 'obenseuer-dashboard-fi.html', 'sw.js', 'manifest.webmanifest'].map(f => path.join(root, f)),
    ...fs.readdirSync(HERE).filter(f => /\.(mjs|js|md)$/.test(f)).map(f => path.join(HERE, f)),
    ...fs.readdirSync(tools).filter(f => /\.(py|css|html|json|txt|md)$/.test(f) && !f.startsWith('feat_') && (!pub || fs.existsSync(path.join(pub, f)))).map(f => path.join(tools, f))].filter(f => fs.existsSync(f));
  let text = files.map(f => [f, fs.readFileSync(f, 'utf8')]);
  if (t.control) text.push(['control', words[0]]);
  await t.brk('1');
  const hits = []; for (const [f, s] of text) for (const w of words) if (s.includes(w)) hits.push(`${path.basename(f)}: ${w}`);
  t.ok(!hits.length, 'forbidden words: ' + hits.slice(0, 6).join(', ')); } },
];
