// Test runner for the dashboard: plain Node (22+) and the installed Chrome or Edge in headless mode. Nothing to install.
//   node tests/run.mjs            all tests, then every positive control (each control breaks the feature on purpose and must turn the test red)
//   node tests/run.mjs --quick    tests only, no controls
//   node tests/run.mjs --only a,b only the named tests
//   node tests/run.mjs --base https://host/path   test a deployed copy (after a publish)
// Prints only red and skipped results plus a summary; the full log goes to tests/out/log.txt, screenshots to tests/out/shots/.
// Exit code 1 when any test fails or any control stays green.
import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import crypto from 'node:crypto';
import { TESTS } from './cases.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, 'out');
const args = process.argv.slice(2);
const QUICK = args.includes('--quick');
const ONLY = (args[args.indexOf('--only') + 1] || '').split(',').filter(x => args.includes('--only') && x);
// site root: the folder that holds obenseuer-dashboard.html (repo root when published, two levels up in the working copy)
const ROOT = [path.join(HERE, '..'), path.join(HERE, '..', '..')].find(p => fs.existsSync(path.join(p, 'obenseuer-dashboard.html')));
if (!ROOT) { console.log('FAIL setup: obenseuer-dashboard.html not found next to tests/ or one level up'); process.exit(1); }
fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true });
const logLines = []; const log = s => logLines.push(s);

// ---------- static server for the site root
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.ttf': 'font/ttf', '.webp': 'image/webp', '.zip': 'application/zip' };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  if (u === '/__blank') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end('<!doctype html><title>blank</title>'); }
  const f = path.join(ROOT, path.normalize(u === '/' ? '/obenseuer-dashboard.html' : u));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end('not found'); }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' });
  fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
// --base URL runs the tests against a deployed copy (e.g. the live site) instead of the local files
const BASE = args.includes('--base') ? args[args.indexOf('--base') + 1].replace(/\/$/, '') : `http://127.0.0.1:${server.address().port}`;

// ---------- headless Chrome over the DevTools protocol
const BROWSERS = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
const exe = process.env.CHROME || BROWSERS.find(p => fs.existsSync(p));
if (!exe) { console.log('FAIL setup: no Chrome or Edge found (set CHROME=path)'); process.exit(1); }
for (const d of fs.readdirSync(OUT).filter(d => d.startsWith('profile'))) { try { fs.rmSync(path.join(OUT, d), { recursive: true, force: true }); } catch { /* still in use by a closing Chrome */ } }
const profile = path.join(OUT, 'profile-' + process.pid);
const chrome = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
  '--disable-extensions', '--disable-gpu', '--hide-scrollbars', '--mute-audio', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((res, rej) => { let buf = ''; const t = setTimeout(() => rej(new Error('Chrome did not start')), 20000);
  chrome.stderr.on('data', d => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); res(m[1]); } }); });

class CDP {
  constructor(url) { this.ws = new WebSocket(url); this.n = 0; this.wait = new Map(); this.subs = [];
    this.ready = new Promise(r => this.ws.addEventListener('open', r));
    this.ws.addEventListener('message', m => { const d = JSON.parse(m.data);
      if (d.id && this.wait.has(d.id)) { const [ok, bad] = this.wait.get(d.id); this.wait.delete(d.id); d.error ? bad(new Error(d.error.message)) : ok(d.result); }
      else this.subs.forEach(f => f(d)); }); }
  send(method, params = {}, sessionId) { const id = ++this.n; this.ws.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise((ok, bad) => this.wait.set(id, [ok, bad])); }
}
const cdp = new CDP(wsUrl); await cdp.ready;
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function newPage() {
  const { browserContextId } = await cdp.send('Target.createBrowserContext');   // fresh storage, cache and service workers for every test
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const s = (m, p) => cdp.send(m, p, sessionId);
  const errors = [], loads = [];
  cdp.subs.push(d => { if (d.sessionId !== sessionId) return;
    if (d.method === 'Runtime.exceptionThrown') errors.push((d.params.exceptionDetails.exception || {}).description || d.params.exceptionDetails.text);
    if (d.method === 'Page.loadEventFired') loads.push(1); });
  await s('Page.enable'); await s('Runtime.enable'); await s('Network.enable');
  await s('Page.addScriptToEvaluateOnNewDocument', { source: 'window.__noCount=1' });   // test visits never reach the public visitor counter (live-site runs too)
  return { targetId, browserContextId, s, errors, loads };
}

// ---------- the object every test gets
function makeT(p, name, control) {
  let broke = 0;
  const t = {
    BASE, control,
    async ev(expr) {   // an expression, or statements with a return
      const go = async body => p.s('Runtime.evaluate', { expression: `(async()=>{ ${body} })()`, awaitPromise: true, returnByValue: true });
      let r = await go('return (' + expr + '\n)');
      if (r.exceptionDetails && /SyntaxError/.test((r.exceptionDetails.exception || {}).description || '')) r = await go(expr);
      if (r.exceptionDetails) throw new Error('page: ' + ((r.exceptionDetails.exception || {}).description || r.exceptionDetails.text).split('\n')[0]); return r.result.value; },
    async open(page = 'obenseuer-dashboard.html', hash = '#/recipes', { fresh = false, wait = 900 } = {}) {
      if (!fresh) { await t.nav(BASE + '/__blank'); await t.ev(`localStorage.setItem("ob-langpick",'"en"'); localStorage.setItem("ob-tipsoff","true"); 1`); }
      await t.nav(BASE + '/' + page + hash); await sleep(wait); },
    async nav(url) { const n = p.loads.length; await p.s('Page.navigate', { url }); for (let i = 0; i < 200 && p.loads.length === n; i++) await sleep(50); },
    async reload(wait = 900) { const n = p.loads.length; await p.s('Page.reload', { ignoreCache: false }); for (let i = 0; i < 200 && p.loads.length === n; i++) await sleep(50); await sleep(wait); },
    async touch(on) { await p.s('Emulation.setTouchEmulationEnabled', on ? { enabled: true, maxTouchPoints: 5 } : { enabled: false }); },   // a phone: (pointer:coarse) matches
    async media(m) { await p.s('Emulation.setEmulatedMedia', { media: m || '' }); },   // 'print' to check the printed layout
    async preload(js) { await p.s('Page.addScriptToEvaluateOnNewDocument', { source: js }); },   // runs before the page's own scripts on every later load
    async size(width, height = 900) { await p.s('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 768 }); await sleep(250); },
    async shot(file) { const { data } = await p.s('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(OUT, 'shots', file + '.png'), Buffer.from(data, 'base64')); },
    async offline(on) { await p.s('Network.emulateNetworkConditions', { offline: on, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }); },
    // positive control: in control runs, break the feature here (a page snippet); in normal runs this does nothing
    async brk(snippet) { broke++; if (control) await t.ev(snippet + '; return 1'); },
    ok(cond, msg) { if (!cond) throw new Error(msg); },
    eq(a, b, msg) { if (a !== b) throw new Error(`${msg}: got ${JSON.stringify(a)}, want ${JSON.stringify(b)}`); },
    sleep, errors: p.errors, get broke() { return broke; },
  };
  return t;
}

async function runOne(tc, control) {
  const p = await newPage();
  const t = makeT(p, tc.name, control); const t0 = Date.now();
  let res;
  try {
    const r = await Promise.race([tc.run(t), sleep(tc.timeout || 45000).then(() => { throw new Error('timeout'); })]);
    if (r && r.skip) res = { st: 'skip', why: r.skip };
    else if (!tc.allowErrors && p.errors.length) res = { st: 'fail', why: 'page error: ' + p.errors[0].split('\n')[0] };
    else res = { st: 'pass' };
  } catch (e) { res = { st: 'fail', why: e.message.split('\n')[0] }; }
  res.ms = Date.now() - t0; res.broke = t.broke;
  await cdp.send('Target.closeTarget', { targetId: p.targetId }).catch(() => {});
  await cdp.send('Target.disposeBrowserContext', { browserContextId: p.browserContextId }).catch(() => {});
  return res;
}

const list = TESTS.filter(x => !ONLY.length || ONLY.includes(x.name));
const sum = { pass: 0, fail: 0, skip: 0, cOk: 0, cBad: 0, cNone: 0 }; let red = 0;
for (const tc of list) {
  const r = await runOne(tc, false);
  sum[r.st]++; log(`${r.st.toUpperCase()} ${tc.name} (${r.ms} ms)${r.why ? ': ' + r.why : ''}`);
  if (r.st === 'fail') { red++; console.log(`FAIL ${tc.name}${tc.bug ? ' [' + tc.bug + ']' : ''}: ${r.why}`); }
  if (r.st === 'skip') console.log(`SKIP ${tc.name}: ${r.why}`);
  if (QUICK || r.st !== 'pass') continue;
  if (!r.broke) { sum.cNone++; console.log(`NO CONTROL ${tc.name}: the test never breaks the feature, so it cannot prove it can fail`); continue; }
  const c = await runOne(tc, true);
  log(`CONTROL ${tc.name}: ${c.st === 'fail' ? 'red as expected (' + c.why + ')' : 'STAYED ' + c.st.toUpperCase()}`);
  if (c.st === 'fail') sum.cOk++; else { sum.cBad++; red++; console.log(`CONTROL STAYED GREEN ${tc.name}: breaking the feature did not turn the test red`); }
}
const line = `${sum.pass} passed, ${sum.fail} failed, ${sum.skip} skipped` + (QUICK ? ' (controls not run)' : `; controls: ${sum.cOk} red as expected, ${sum.cBad} stayed green, ${sum.cNone} missing`);
console.log(line); log(line);
// stamp for the publish step: which page files this run covered and whether it was a full green run (publish refuses otherwise)
{ const files = ['obenseuer-dashboard.html', 'obenseuer-dashboard-uk.html', 'obenseuer-dashboard-fi.html', 'sw.js'];
  const hashes = Object.fromEntries(files.map(f => { const fp = path.join(ROOT, f); return [f, fs.existsSync(fp) ? crypto.createHash('sha256').update(fs.readFileSync(fp)).digest('hex') : null]; }));
  fs.writeFileSync(path.join(OUT, args.includes('--base') ? 'last-run-remote.json' : 'last-run.json'), JSON.stringify({ at: new Date().toISOString(), base: BASE, full: !QUICK && !ONLY.length, green: !red && !sum.cNone && !sum.skip, ...sum, hashes }, null, 1)); }
fs.writeFileSync(path.join(OUT, 'log.txt'), logLines.join('\n') + '\n');
await cdp.send('Browser.close').catch(() => {}); await new Promise(r => { chrome.once('exit', r); setTimeout(r, 5000); }); chrome.kill(); server.close();
try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* removed on the next run */ }
process.exit(red || sum.cNone ? 1 : 0);
