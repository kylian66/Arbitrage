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
// ── Dashboard : données réelles ou « Disponible bientôt », jamais de simulation ──
await login('Pro'); await page.evaluate(() => { localStorage.removeItem('arb_dash_v3_a@t.com'); showNav('dashboard'); }); await page.waitForTimeout(1500);
const dash = () => page.evaluate(() => document.getElementById('screen-dashboard').innerText);
check('dashboard : aucun mot « Simulation »', !/simulat/i.test(await dash()));
check('dashboard : indice = valeur du cache (5 000,00)', await page.evaluate(() => [...document.querySelectorAll('#dash-grid [data-s="IDX.SPX"][data-f="last"]')].some(e => /5\s?000,00/.test(e.textContent))));
check('dashboard : variation vs veille (+1,01 %)', await page.evaluate(() => [...document.querySelectorAll('#dash-grid [data-s="IDX.SPX"][data-f="pct"]')].some(e => /1,01/.test(e.textContent))));
check('dashboard : pays sans donnée → « Bientôt »', await page.evaluate(() => /Bientôt/.test(document.querySelector('#dash-grid').innerText)));
check('dashboard : pastille source datée', await page.evaluate(() => /Données réelles/.test(document.getElementById('dash-src').textContent)));
await page.evaluate(() => { localStorage.setItem('arb_dash_v3_a@t.com', JSON.stringify({ pages: [{ id: 'p1', name: 'Test', tpl: null, items: [
  { uid: 'c1', type: 'credit', x: 0, y: 0, w: 4, h: 4, cfg: { syms: ['CRD.ITRAXX'] } },
  { uid: 'g1', type: 'govies', x: 4, y: 0, w: 8, h: 5, cfg: { ctry: ['US', 'FR'], mats: ['10Y'] } }] }], active: 'p1' })); showNav('welcome'); showNav('dashboard'); }); await page.waitForTimeout(1200);
check('widget crédit sans données → « Disponible bientôt »', await page.evaluate(() => /disponible bientôt/i.test(document.querySelector('.wd[data-id="c1"]')?.innerText || '')));
check('taux souverains : US réel, FR « Bientôt »', await page.evaluate(() => { const t = document.querySelector('.wd[data-id="g1"]')?.innerText || ''; return /4,250/.test(t) && /Bientôt/.test(t); }));
check('aucune erreur JS (dashboard)', errors.length === 0, errors.join(' | '));
await page.evaluate(() => localStorage.removeItem('arb_dash_v3_a@t.com')); await page.evaluate(() => { showNav('welcome'); showNav('dashboard'); }); await page.waitForTimeout(1200);
await page.locator('#dash-grid [data-open="EQ.AAPL"]').first().click(); await page.waitForTimeout(900);
check('fiche action : fondamentaux du cache (capitalisation 1 235 Md)', await page.evaluate(() => /Capitalisation/.test(document.getElementById('dd-fund')?.innerText || '') && /1\s?235/.test(document.getElementById('dd-fund')?.innerText || '')));
check('fiche action : plus de pastille « Simulation »', await page.evaluate(() => !/simulat/i.test(document.getElementById('dash-detail')?.innerText || '')));
await page.keyboard.press('Escape');
await page.evaluate(() => { localStorage.setItem('arb_dash_v3_a@t.com', JSON.stringify({ pages: [{ id: 'p1', name: 'T', tpl: null, items: [{ uid: 'h1', type: 'heatmap', x: 0, y: 0, w: 8, h: 7, cfg: { index: 'SP' } }] }], active: 'p1' })); showNav('welcome'); showNav('dashboard'); }); await page.waitForTimeout(1200);
check('heatmap : cases = capitalisations du cache (4 actions US)', await page.evaluate(() => document.querySelectorAll('.wd[data-id="h1"] .tm').length) === 4);
check('heatmap : l\'indice US n\'inclut pas les valeurs européennes', await page.evaluate(() => !document.querySelector('.wd[data-id="h1"] [data-open="EQ.MC"]')));
await page.evaluate(() => { localStorage.setItem('arb_dash_v3_a@t.com', JSON.stringify({ pages: [{ id: 'p1', name: 'T', tpl: null, items: [{ uid: 'e1', type: 'econ-calendar', x: 0, y: 0, w: 8, h: 6, cfg: { ctry: ['US', 'DE'] } }] }], active: 'p1' })); showNav('welcome'); showNav('dashboard'); }); await page.waitForTimeout(1200);
const cal = await page.evaluate(() => document.querySelector('.wd[data-id="e1"]')?.innerText || '');
check('calendrier : filtre pays (US, publication allemande, mondial ; pas JP)', /test US/.test(cal) && /German/.test(cal) && /mondial/.test(cal) && !/test JP/.test(cal), cal);
check('calendrier : consensus affiché, pas de colonne « Réel » vide, source citée', /1\.2%/.test(cal) && !/R[ée]el/i.test(cal) && /faireconomy/i.test(cal), cal);
check('carte « Prochain événement » alimentée', await page.evaluate(() => /Évènement test US/.test(document.getElementById('mk-ev')?.innerText || '')));
await login('Free'); await page.evaluate(() => { showNav('welcome'); showNav('dashboard'); }); await page.waitForTimeout(1500);
check('Free : titre de marché vieux d\'une minute visible (plus de retard)', await page.evaluate(() => /Titre marché récent/.test(document.getElementById('nw-track')?.innerText || '')));
check('plus de badge « Retard 15 min »', await page.evaluate(() => !/Retard 15/.test(document.getElementById('mk-strip')?.innerText || '')));
await login('admin'); await page.evaluate(() => showNav('admin')); await page.waitForTimeout(400);
check('admin : écran éditeur affiché', await page.evaluate(() => !!document.getElementById('screen-admin')?.offsetParent));
check('aucune erreur JS', errors.length === 0, errors.join(' | '));
await browser.close(); srv.close();
const bad = results.filter(x => !x).length; console.log(`\n${bad} échec(s) sur ${results.length}`); process.exit(bad ? 1 : 0);
