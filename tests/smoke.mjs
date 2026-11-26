// Smoke test navigateur : serveur statique + Chrome local + fetch simulé (mock.js). Usage : cd tests && npm i && npm test
import { chromium } from 'playwright-core';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), front = path.join(here, '..', 'frontend');
const srv = http.createServer((q, r) => { const f = path.join(front, decodeURIComponent(q.url.split('?')[0]).replace(/^\/$/, '/front.html'));
  if (!f.startsWith(front) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : f.endsWith('.png') ? 'image/png' : 'text/plain' }); fs.createReadStream(f).pipe(r); }).listen(0);
const port = srv.address().port, results = [];
const check = (name, ok, info = '') => { results.push(ok); console.log((ok ? '  ok   ' : '  FAIL ') + name + (ok ? '' : ' ' + info)); };
const browser = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = []; page.on('pageerror', e => errors.push(e.message));
await page.goto(`http://localhost:${port}/front.html`); await page.waitForTimeout(800);
await page.addScriptTag({ path: path.join(here, 'mock.js') });
const login = plan => page.evaluate(async plan => { localStorage.clear(); sbSession = { access_token: 'x', refresh_token: '', user_id: 'me1' };
  currentUser = { email: 'a@t.com', name: 'Joueur', plan, ...profExtra({ name: 'Joueur' }) };
  document.getElementById('page-login').classList.add('page-out'); document.getElementById('page-app').classList.add('page-in');
  await loadQuestions(); await loadProgress(); updateUserUI(); }, plan);
await login('Free');
check('catalogue chargé (7 questions)', await page.evaluate(() => libAll().length) === 7);
check('contenu non exposé avant réponse', await page.evaluate(() => !JSON.stringify(libAll()).includes('Énoncé')));
await page.evaluate(() => { qcfg.len = 3; showNav('welcome'); startQuiz(); }); await page.waitForSelector('#answers .answer-btn');
await page.locator('#answers .answer-btn').first().click(); await page.waitForSelector('#btn-next.show');
check('réponse validée côté serveur (XP affiché)', await page.evaluate(() => /XP/.test(document.body.innerText)));
check('lecteur d\'écran : « Bonne/Mauvaise réponse »', await page.evaluate(() => !!document.querySelector('#answers .sr-only')));
const cur = await page.evaluate(() => state.current); await page.evaluate(() => { const b = document.getElementById('btn-next'); b.click(); b.click(); });
check('double-clic « suivante » = 1 seule avancée', await page.evaluate(() => state.current) === cur + 1);
await page.evaluate(() => { quizLaunch(libAll().filter(q => q.id === 'q7'), { timer: 0 }); }); await page.waitForSelector('#qn-in');
await page.fill('#qn-in', '0,52'); await page.evaluate(() => document.getElementById('qn-form').requestSubmit());
await page.waitForSelector('#btn-next.show'); check('numérique : 0,52 accepté', await page.evaluate(() => state.score) === 1);
for (const s of ['dashboard', 'welcome', 'library', 'leaderboard', 'profile']) { await page.evaluate(s => showNav(s), s); await page.waitForTimeout(400); }
check('Free : bouton Passer Pro visible', await page.evaluate(() => getComputedStyle(document.getElementById('btn-upgrade')).display !== 'none'));
await page.evaluate(() => { window.fetch = async () => { throw new TypeError('x'); }; });
check('rpc hors ligne → message clair', await page.evaluate(async () => { try { await rpc('my_stats'); } catch (e) { return /connexion|ligne/i.test(e.message); } return false; }));
await login('admin'); await page.evaluate(() => showNav('admin')); await page.waitForTimeout(400);
check('admin : écran éditeur affiché', await page.evaluate(() => !!document.getElementById('screen-admin')?.offsetParent));
check('aucune erreur JS', errors.length === 0, errors.join(' | '));
await browser.close(); srv.close();
const bad = results.filter(x => !x).length; console.log(`\n${bad} échec(s) sur ${results.length}`); process.exit(bad ? 1 : 0);
