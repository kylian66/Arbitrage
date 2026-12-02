#!/usr/bin/env python3
"""Ingestion des données de marché → Supabase (cache lu par le front). Python 3 standard, aucune dépendance.

  python3 market/ingest.py verify              teste chaque ticker Yahoo de l'univers (n'écrit rien)
  python3 market/ingest.py quotes              affiche les cotations (n'écrit rien)
  python3 market/ingest.py quotes --write      écrit market_quotes
  python3 market/ingest.py seed --write        crée/maj market_symbols (univers de départ)
  python3 market/ingest.py new_symbols [--write]   tickers ajoutés depuis l'interface : nom + historiques
  python3 market/ingest.py hist --pers 1J,1S --write | news --write | yields --write
  python3 market/ingest.py fundamentals [--only AAPL,MC.PA] [--write]   capitalisation, PER, rendement, 52 s, résultats
  python3 market/ingest.py news_finnhub | news_marketaux [--write]       titres (clés FINNHUB_KEY, MARKETAUX_KEY)
  python3 market/ingest.py crypto [--write]                              top 50, dominance, Fear & Greed, titres crypto (clé COINGECKO_KEY)
  python3 market/ingest.py calendar [--write]                            calendrier économique de la semaine
  python3 market/ingest.py tick                une passe unique pour tâche planifiée (voir .github/workflows/market-ingest.yml)
  python3 market/ingest.py run                 boucle : cotations 5 min, historiques courts 30 min, longs 6 h, taux/news 1 h
Écriture = clé SUPABASE_SERVICE_KEY (.env à la racine). Sans --write : lecture seule, rien n'est envoyé à Supabase."""
import argparse, json, os, pathlib, re, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import universe
from providers import yahoo, official, rss, finnhub, marketaux, faireconomy, tag, crypto, chain, logos
from providers.http import Blocked

ROOT = pathlib.Path(__file__).resolve().parent.parent
def env():
    e = dict(os.environ)
    p = ROOT / '.env'
    if p.exists():
        for l in p.read_text().splitlines():
            if '=' in l and not l.strip().startswith('#'):
                k, v = l.split('=', 1); e.setdefault(k.strip(), v.strip().strip('"\''))
    return e
E = env()
os.environ.setdefault('FRED_KEY', E.get('FRED_KEY', ''))
for k in ('BDF_KEY', 'FINNHUB_KEY', 'MARKETAUX_KEY', 'COINGECKO_KEY'): os.environ.setdefault(k, E.get(k, ''))
if not os.environ.get('COINGECKO_KEY'): os.environ['COINGECKO_KEY'] = E.get('COIN_GECKO_KEY', '')      # ancien nom toléré

class DB:
    """Client REST minimal (service_role). Sans --write, aucune méthode n'est appelée."""
    def __init__(self):
        self.url, self.key = E.get('SUPABASE_URL', '').rstrip('/'), E.get('SUPABASE_SERVICE_KEY', '')
        if not (self.url and self.key): sys.exit('SUPABASE_URL / SUPABASE_SERVICE_KEY manquants dans .env')
    def _req(self, method, path, body=None, prefer=None):
        h = {'apikey': self.key, 'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'}
        if prefer: h['Prefer'] = prefer
        r = urllib.request.Request(f'{self.url}/rest/v1/{path}', method=method, headers=h, data=json.dumps(body, default=str).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(r, timeout=30) as f: t = f.read(); return json.loads(t) if t else None
        except urllib.error.HTTPError as e: sys.exit(f'Supabase {e.code} sur {path} : {e.read().decode()[:300]}')
    def select(self, path): return self._req('GET', path)
    def upload(self, bucket, path, data, ctype='image/webp'):
        h = {'apikey': self.key, 'Authorization': 'Bearer ' + self.key, 'Content-Type': ctype, 'x-upsert': 'true', 'cache-control': 'max-age=604800'}
        r = urllib.request.Request(f'{self.url}/storage/v1/object/{bucket}/{urllib.parse.quote(path)}', method='POST', headers=h, data=data)
        try:
            with urllib.request.urlopen(r, timeout=30) as f: f.read()
        except urllib.error.HTTPError as e: raise RuntimeError(f'Storage {e.code} : {e.read().decode()[:200]}')
    def upsert(self, table, rows, conflict=None):
        for i in range(0, len(rows), 200):
            q = f'{table}' + (f'?on_conflict={conflict}' if conflict else '')
            self._req('POST', q, rows[i:i+200], 'resolution=merge-duplicates,return=minimal')
    def status(self, provider, ok, err=None, n_ok=0, n_err=0):
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        row = {'provider': provider, 'symbols_ok': n_ok, 'symbols_err': n_err}
        if ok: row['last_ok'] = now
        if err: row.update(last_error=str(err)[:300], last_error_at=now)
        self.upsert('market_status', [row], 'provider')

def active_symbols(db, provider):
    return db.select(f'market_symbols?select=sym,ticker,kind&provider=eq.{provider}&active=eq.true&limit=2000') if db else \
           [s for s in universe.build() if s['provider'] == provider]

def iso(ts): return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat() if ts else None

# ───────── commandes ─────────
def cmd_verify(a):
    syms = [s for s in universe.build() if s['provider'] == 'yahoo']; bad = []
    def err(t, e): bad.append((t, str(e)[:60]))
    try: got = yahoo.quotes([s['ticker'] for s in syms], on_error=err)
    except Blocked as e: print('BLOQUÉ :', e); return
    print(f'{len(got)}/{len(syms)} tickers Yahoo OK')
    for t, e in sorted(bad): print('  KO ', t, e)

def cmd_seed(a):
    rows = universe.build()
    if not a.write: print(len(rows), 'symboles (dry-run) ; ex.', rows[0], rows[60]); return
    db = DB(); keep = ('sym','provider','ticker','kind','name','country','sector','region','mcap','domain')
    db.upsert('market_symbols', [{k: r.get(k) for k in keep} for r in rows], 'sym')   # mêmes clés partout (exigé par PostgREST); print(len(rows), 'symboles écrits')

def _yahoo_rows(db, a):
    syms = active_symbols(db, 'yahoo'); by_t = {}
    for s in syms: by_t.setdefault(s['ticker'], []).append(s['sym'])
    return syms, by_t

def _inverted(ticker, sym):
    """Seules les devises internes (FX.<devise> = USD par unité) sont inversées, pas un ticker ajouté par un utilisateur."""
    return sym.startswith('FX.') and ticker.startswith('USD') and ticker.endswith('=X')

def cmd_new_symbols(a, db=None):
    """Tickers ajoutés depuis l'interface (sans nom) : nom + historiques. Sans aucune donnée après 24 h → désactivé."""
    db = db or DB()
    new = db.select('market_symbols?select=sym,ticker,created_at&provider=eq.yahoo&active=eq.true&name=is.null&limit=50')
    found, dead = {}, []
    for s in new:
        try: name = yahoo.describe(s['ticker'])
        except Exception as e: print('  ', s['ticker'], 'ignoré :', str(e)[:50]); continue
        if name: found[s['ticker']] = (s['sym'], name)
        elif (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(s['created_at'])).total_seconds() > 86400: dead.append(s['sym'])
    print(f'nouveaux tickers : {len(new)} à traiter, {len(found)} trouvés, {len(dead)} désactivés')
    if not a.write: return
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    if found:
        rows = []
        for per in ('1J', '1S', '1M', '3M', '1A', '5A'):
            try: got = yahoo.hists(list(found), per)
            except Blocked as e: print('historiques des nouveaux tickers ignorés :', e); break
            rows += [dict(sym=found[t][0], per=per, t=ts, v=vs, ts=now) for t, (ts, vs) in got.items()]
        if rows: db.upsert('market_hist', rows, 'sym,per')
    for sym, name in found.values(): db._req('PATCH', 'market_symbols?sym=eq.' + urllib.parse.quote(sym), {'name': name})
    for sym in dead: db._req('PATCH', 'market_symbols?sym=eq.' + urllib.parse.quote(sym), {'active': False})

def cmd_quotes(a, db=None):
    db = db or (DB() if a.write else None); syms, by_t = _yahoo_rows(db, a); errs = []
    try: got = yahoo.quotes(list(by_t), on_error=lambda t, e: errs.append((t, str(e)[:50])))
    except Blocked as e:
        if db: db.status('yahoo', False, e, 0, len(by_t))
        sys.exit(str(e))
    rows = []
    for t, q in got.items():
        for sym in by_t[t]:
            r = dict(q); r['sym'] = sym
            if _inverted(t, sym):                                    # FX.<devise> = USD par devise
                for k in ('last','open','hi','lo','prev_close'):
                    if r.get(k): r[k] = 1 / r[k]
                r['hi'], r['lo'] = (1 / q['lo'] if q.get('lo') else None), (1 / q['hi'] if q.get('hi') else None)
            r['src_ts'] = iso(r.get('src_ts')); r['ts'] = dt.datetime.now(dt.timezone.utc).isoformat(); rows.append(r)
    print(f'{len(got)}/{len(by_t)} tickers ok, {len(errs)} erreurs', errs[:5])
    if not a.write:
        for r in rows[:8]: print(' ', r['sym'], r['last'], r['prev_close'], r['state'], r['currency'])
        return
    db.upsert('market_quotes', rows, 'sym'); db.status('yahoo', True, errs[0] if errs else None, len(got), len(errs))

def cmd_hist(a, db=None):
    db = db or (DB() if a.write else None); syms, by_t = _yahoo_rows(db, a); pers = a.pers.split(','); rows, errs = [], []
    for p in pers:
        try: got = yahoo.hists(list(by_t), p, on_error=lambda t, e: errs.append((t, p)))
        except Blocked as e: sys.exit(str(e))
        for t, (ts, vs) in got.items():
            for sym in by_t[t]:
                rows.append(dict(sym=sym, per=p, t=ts, v=[1 / x for x in vs] if _inverted(t, sym) else vs, ts=dt.datetime.now(dt.timezone.utc).isoformat()))
    print(len(rows), 'séries,', len(errs), 'erreurs')
    if a.write: db.upsert('market_hist', rows, 'sym,per')

def cmd_yields(a, db=None):
    db = db or (DB() if a.write else None); now = dt.datetime.now(dt.timezone.utc).isoformat(); rows, notes = [], []
    def put(sym, last, prev, d):
        rows.append(dict(sym=sym, last=last, prev_close=prev, open=prev, hi=last, lo=last, state='CLOSED', src_ts=d + 'T00:00:00+00:00', ts=now))
    try:
        cur, prv = official.treasury_curve()
        for s in [x for x in universe.build() if x['provider'] == 'treasury']:
            if cur.get(s['ticker']): put(s['sym'], float(cur[s['ticker']]), float(prv[s['ticker']]) if prv else None, dt.datetime.strptime(cur['Date'], '%m/%d/%Y').date().isoformat())
        notes.append('treasury ok')
    except Exception as e: notes.append(f'treasury KO {e}')
    for s in [x for x in universe.build() if x['provider'] == 'ecb' and x['sym'].startswith('GOV.EA.')]:
        try:
            o = official.ecb_curve(s['sym'].rsplit('.', 1)[1]); put(s['sym'], o[-1][1], o[-2][1] if len(o) > 1 else None, o[-1][0])
        except Exception as e: notes.append(f"{s['sym']} KO {str(e)[:40]}")
    for sym, fn in (('RATE.ESTR', official.ecb_estr), ('RATE.DFR', official.ecb_dfr), ('RATE.SOFR', official.nyfed_sofr)):
        try: o = fn(); put(sym, o[-1][1], o[-2][1] if len(o) > 1 else None, o[-1][0])
        except Exception as e: notes.append(f'{sym} KO {str(e)[:40]}')
    for s in [x for x in universe.build() if x['provider'] in ('bundesbank', 'boe', 'fred', 'boc', 'mof', 'bdf', 'bis')]:      # Bund (Bundesbank), gilts / SONIA / Bank Rate (BoE)
        try:
            o = official.series_for(s['sym'], s['ticker'], s['provider'], 20)
            if o: put(s['sym'], o[-1][1], o[-2][1] if len(o) > 1 else None, o[-1][0])
            else: notes.append(f"{s['sym']} vide")
        except Exception as e: notes.append(f"{s['sym']} KO {str(e)[:30]}")
    print(len(rows), 'taux ;', '; '.join(notes))
    if not a.write:
        for r in rows[:6]: print(' ', r['sym'], r['last'], r['prev_close'])
        return
    db.upsert('market_quotes', rows, 'sym')
    for p in ('treasury', 'ecb', 'nyfed', 'bundesbank', 'boe', 'boc', 'mof', 'bdf'): db.status(p, True)
    db.status('bis', not any(n.startswith(BIS_SYMS) for n in notes), next((n for n in notes if n.startswith(BIS_SYMS)), None))
    db.status('fred', not any(n.startswith(('CRD.', 'BE.', 'RATE.FED')) for n in notes), next((n for n in notes if n.startswith(('CRD.', 'BE.', 'RATE.FED'))), None))

BIS_SYMS = tuple(s[0] for s in universe.BIS_RATES)

def cmd_news(a, db=None):
    db = db or (DB() if a.write else None); items = rss.fetch(); errs = [i['_error'] for i in items if '_error' in i]; items = [i for i in items if '_error' not in i]
    print(len(items), 'titres ;', errs)
    if not a.write:
        for i in items[:5]: print(' ', i['src'], i['title'][:70])
        return
    db.upsert('market_news', items, 'id'); db.status('rss', True, errs[0] if errs else None, len(items), len(errs))

def cmd_news_market(a, db=None):
    """Actualités de marché (yfinance) → market_news, thème « Marchés » ; supprime les titres de plus de 10 jours."""
    db = db or (DB() if a.write else None); errs = []
    try: items = yahoo.news(universe.NEWS_TOPICS, on_error=lambda t, e: errs.append((t, str(e)[:40])))
    except Blocked as e:
        if db: db.status('news_yahoo', False, e, 0, len(universe.NEWS_TOPICS))
        sys.exit(str(e))
    print(len(items), 'titres de marché ;', len(errs), 'erreurs', errs[:3])
    if not a.write:
        for i in items[:6]: print(' ', i['src'], '|', i['sym'], '|', i['title'][:70])
        return
    db.upsert('market_news', items, 'id')
    db._req('DELETE', 'market_news?ts=lt.' + urllib.parse.quote((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=10)).isoformat()))
    db.status('news_yahoo', len(items) > 0, errs[0] if errs else None, len(items), len(errs))

def _news_out(a, db, provider, items, errs):
    items = tag.dedupe([i for i in items if i])
    print(f'{provider} : {len(items)} titres ({sum(1 for i in items if i["sym"])} rattachés) ;', len(errs), 'erreurs', errs[:3])
    if not a.write:
        for i in items[:8]: print(' ', i['src'], '|', i['sym'], '|', i['title'][:70])
        return
    if items: db.upsert('market_news', items, 'id')
    db.status(provider, bool(items) or not errs, errs[0] if errs else None, len(items), len(errs))

def cmd_news_finnhub(a, db=None):
    """Titres de marché + titres par société américaine (Finnhub) → market_news."""
    db = db or (DB() if a.write else None); errs, items = [], []
    us = [(t, s, rx) for t, s, rx, reg in universe.companies() if reg == 'US']
    try:
        items += finnhub.market()
        found = finnhub.company(us, on_error=lambda t, e: errs.append((t, str(e)[:40])))
        items += sorted(found, key=lambda i: i['ts'], reverse=True)[:40]
    except Exception as e: errs.append(('finnhub', str(e)[:60]))      # quota ou clé absente : la passe continue sans Finnhub
    _news_out(a, db, 'finnhub', items, errs)

def cmd_news_marketaux(a, db=None):
    """2 requêtes Marketaux : presse française + un lot tournant de valeurs européennes (un lot différent chaque heure)."""
    db = db or (DB() if a.write else None); errs, items = [], []
    comp = [(t, s, rx) for t, s, rx, reg in universe.companies() if reg != 'US']
    batches = [comp[i:i+10] for i in range(0, len(comp), 10)]
    batch = batches[int(time.time() // 3600) % len(batches)]
    for name, fn in (('français', lambda: marketaux.french(comp)), ('valeurs', lambda: marketaux.companies_news(batch))):
        try: items += fn()
        except Exception as e: errs.append((name, str(e)[:60]))
    _news_out(a, db, 'marketaux', items, errs)

def cmd_calendar(a, db=None):
    """Calendrier économique de la semaine → market_events. Un évènement reprogrammé est retiré de son ancienne heure ;
    les lignes dont le couple (pays, titre) n'est pas dans le flux (saisie manuelle) ne sont jamais touchées."""
    db = db or (DB() if a.write else None)
    try: rows = faireconomy.week()
    except Exception as e:
        if db: db.status('calendar', False, str(e)[:80], 0, 1)
        print('calendrier ignoré :', str(e)[:80]); return
    print(f'calendrier : {len(rows)} évènements ({sum(1 for r in rows if r["imp"] == 3)} à fort impact)')
    if not a.write:
        for r in [r for r in rows if r['imp'] == 3][:6]: print(' ', r['at'][:16], r['country'], r['title'], '| prév.', r['fcst'], '| préc.', r['prev'])
        return
    if not rows: db.status('calendar', False, 'flux vide', 0, 1); return
    when = dt.datetime.fromisoformat
    keys = {(r['country'], r['title']) for r in rows}
    slots = {(when(r['at']), r['country'], r['title']) for r in rows}
    first, last = (urllib.parse.quote(f(r['at'] for r in rows)) for f in (min, max))
    old = db.select(f'market_events?select=id,at,country,title&at=gte.{first}&at=lte.{last}&limit=1000')
    moved = [str(o['id']) for o in old if (o['country'], o['title']) in keys and (when(o['at']), o['country'], o['title']) not in slots]
    db.upsert('market_events', rows, 'at,country,title')
    if moved: db._req('DELETE', f"market_events?id=in.({','.join(moved)})")
    db.status('calendar', True, None, len(rows), 0)

def cmd_crypto(a, db=None):
    """Crypto « lente » : top 50 et agrégats (CoinGecko), Fear & Greed, titres CoinDesk → tables market_*.
    Chaque source échoue séparément ; les cours en direct sont lus par le navigateur."""
    db = db or (DB() if a.write else None); now = dt.datetime.now(dt.timezone.utc).isoformat()
    syms, quotes, funds, hist, errs = [], [], [], [], []
    def sym(s, ticker, provider, name): syms.append(dict(sym=s, provider=provider, ticker=ticker, kind='px', name=name, active=True))
    def quote(s, last, prev, hi=None, lo=None, src_ts=None):
        quotes.append(dict(sym=s, last=last, prev_close=prev, open=prev, hi=hi, lo=lo, state='REGULAR', src_ts=src_ts or now, ts=now))
    coins = []
    try: coins = crypto.coins()
    except Exception as e: errs.append(('coingecko', str(e)[:60]))
    for c in coins:
        sym(c['sym'], c['ticker'], 'coingecko', c['name']); quote(c['sym'], c['last'], c['prev_close'], c['hi'], c['lo'], c['src_ts'])
        funds.append(dict(sym=c['sym'], data=c['data'], ts=now))
    try:
        for s, (name, last, prev) in crypto.global_().items(): sym(s, s, 'coingecko', name); quote(s, last, prev)
    except Exception as e: errs.append(('coingecko global', str(e)[:60]))
    try:
        fg = crypto.fear_greed()
        if fg:
            sym('CXG.FNG', 'CXG.FNG', 'alternative', 'Fear & Greed crypto'); quote('CXG.FNG', fg[-1][1], fg[-2][1] if len(fg) > 1 else None, src_ts=iso(fg[-1][0]))
            for per, days in (('1M', 31), ('3M', 93)):
                part = fg[-days:]
                if len(part) > 1: hist.append(dict(sym='CXG.FNG', per=per, t=[t for t, _ in part], v=[v for _, v in part], ts=now))
    except Exception as e: errs.append(('fear & greed', str(e)[:60]))
    news = rss.fetch(feeds=rss.CRYPTO_FEEDS, headers=crypto.UA)
    errs += [('rss', i['_error'][:60]) for i in news if '_error' in i]; news = crypto.attach([i for i in news if '_error' not in i], coins)
    print(f'crypto : {len(coins)} cryptos, {len(quotes) - len(coins)} agrégats, {len(news)} titres ;', len(errs), 'erreurs', errs[:3])
    if not a.write:
        for r in quotes[:3] + quotes[-5:]: print(' ', r['sym'], r['last'], r['prev_close'])
        return
    if syms: db.upsert('market_symbols', syms, 'sym')
    if coins:      # une crypto sortie du top 50 n'est plus proposée
        keep = ','.join(c['sym'] for c in coins)
        db._req('PATCH', f'market_symbols?sym=like.CX.*&sym=not.in.({keep})', {'active': False})
    if quotes: db.upsert('market_quotes', quotes, 'sym')
    if funds: db.upsert('market_fundamentals', funds, 'sym')
    if hist: db.upsert('market_hist', hist, 'sym,per')
    if news: db.upsert('market_news', news, 'id')
    db.status('coingecko', bool(coins), errs[0] if errs else None, len(quotes), len(errs))

def cmd_onchain(a, db=None):
    """Réseau Bitcoin (mempool.space), DeFi (DefiLlama) et liste des ETF crypto → tables market_*. Chaque source échoue séparément."""
    db = db or (DB() if a.write else None); now = dt.datetime.now(dt.timezone.utc).isoformat()
    syms, quotes, funds, hist, errs = [], [], [], [], []
    def put(s, name, provider, last, prev, data=None, hs=None):
        syms.append(dict(sym=s, provider=provider, ticker=s, kind='px', name=name, active=True))
        quotes.append(dict(sym=s, last=last, prev_close=prev, open=prev, hi=None, lo=None, state='REGULAR', src_ts=now, ts=now))
        if data: funds.append(dict(sym=s, data=data, ts=now))
        for per, (t, v) in (hs or {}).items(): hist.append(dict(sym=s, per=per, t=t, v=v, ts=now))
    btc = {}
    try: btc = chain.bitcoin()
    except Exception as e: errs.append(('mempool', str(e)[:60]))
    if 'hash' in btc: put('CXN.HASH', 'Hashrate Bitcoin (EH/s)', 'mempool', btc['hash'][0], btc['hash'][1], hs=btc['hash'][2])
    if 'diff' in btc: put('CXN.DIFF', 'Difficulté Bitcoin (T)', 'mempool', btc['diff'][0], btc['diff'][1], btc['diff'][2])
    if 'fee' in btc: put('CXN.FEE', 'Frais Bitcoin (sat/vB)', 'mempool', btc['fee'][0], None, btc['fee'][1])
    if 'memp' in btc: put('CXN.MEMP', 'Mempool Bitcoin (transactions)', 'mempool', btc['memp'][0], None, btc['memp'][1])
    df = {}
    try: df = chain.defi()
    except Exception as e: errs.append(('defillama', str(e)[:60]))
    if 'tvl' in df: put('DFL.TVL', 'TVL DeFi totale', 'defillama', df['tvl'][0], df['tvl'][1], {'chains': [[n, round(v, 3)] for n, v in df.get('chains', [])]}, df['tvl'][2])
    if 'stable' in df: put('DFL.STB', 'Capitalisation des stablecoins', 'defillama', df['stable'][0], df['stable'][1],
                            {'top': [[s, round(v, 3), d1 and round(d1, 3), d7 and round(d7, 3)] for s, v, d1, d7 in df.get('top', [])]}, df['stable'][2])
    etfs = [dict(sym='ETF.' + t, provider='yahoo', ticker=t, kind='px', name=n, active=True) for t, n in chain.ETFS]
    print(f'onchain : {len(quotes)} indicateurs, {len(hist)} séries, {len(etfs)} ETF ;', len(errs), 'erreurs', errs[:3])
    if not a.write:
        for r in quotes: print(' ', r['sym'], r['last'], r['prev_close'])
        for r in funds: print(' ', r['sym'], str(r['data'])[:140])
        return
    db.upsert('market_symbols', etfs + syms, 'sym')
    if quotes: db.upsert('market_quotes', quotes, 'sym')
    if funds: db.upsert('market_fundamentals', funds, 'sym')
    if hist: db.upsert('market_hist', hist, 'sym,per')
    db.status('onchain', bool(quotes), errs[0] if errs else None, len(quotes), len(errs))

def cmd_logos(a, db=None):
    """Logos des actions, tickers ajoutés et cryptos : une récupération, puis stockage dans Supabase Storage (bucket « logos »).
    Les symboles sans logo sont traités par lots (a.limit) ; un échec est retenté 7 jours plus tard ; un logo est revérifié tous les 90 jours.
    Nécessite supabase/add_storage.sql et add_logos.sql."""
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    if db:
        rows = db.select('market_symbols?select=sym,ticker,provider,domain,logo,logo_checked_at&active=eq.true&or=(sym.like.EQ.*,sym.like.Y.*,sym.like.CX.*)&limit=2000')
        age = lambda r: (now - dt.datetime.fromisoformat(r['logo_checked_at'])).total_seconds() / 86400 if r.get('logo_checked_at') else 1e9
        rows = [r for r in rows if (not r.get('logo') and age(r) >= 7) or (r.get('logo') and age(r) >= 90)]
        rows.sort(key=lambda r: (bool(r.get('logo')), -age(r)))
    else:      # essai local sans base : --only EQ.AAPL,Y.SHOP (domaine déduit du catalogue)
        by = {s['sym']: s for s in universe.build()}
        rows = [dict(by[k]) for k in (a.only.split(',') if a.only else []) if k in by]
    rows = rows[:a.limit]
    imgs = {}
    if any(r['sym'].startswith('CX.') for r in rows) and db:
        imgs = {r['sym']: (r['data'] or {}).get('img') for r in db.select('market_fundamentals?select=sym,data&sym=like.CX.*&limit=200')}
    ok = bad = 0; errs = []
    for r in rows:
        sym = r['sym']; dom = r.get('domain'); patch = {}
        if not dom and sym.startswith('Y.'):
            dom = logos.domain_of(yahoo.website(r['ticker']))
            if dom: patch['domain'] = dom
        data, why = logos.find(sym, dom, imgs.get(sym) if sym.startswith('CX.') else None)
        path = re.sub(r'[^A-Za-z0-9._-]', '_', sym) + '.webp'
        if data and db:
            try: db.upload('logos', path, data); patch['logo'] = path
            except RuntimeError as e: data, why = None, str(e)
        print(f"  {sym:12} {'ok  ' + why + f' {len(data) // 1024 or 1} Ko' if data else 'échec : ' + why}")
        ok += bool(data); bad += not data
        if not data: errs.append((sym, why[:40]))
        if db: db._req('PATCH', 'market_symbols?sym=eq.' + urllib.parse.quote(sym), dict(patch, logo_checked_at=now.isoformat()))
    print(f'logos : {ok} ajoutés, {bad} sans résultat sur {len(rows)} traités')
    if db: db.status('logos', True, errs[0] if errs else None, ok, bad)

def cmd_fundamentals(a, db=None, limit=None):
    """Fondamentaux des actions (Yahoo) → market_fundamentals ; complète market_symbols.domain si absent."""
    db = db or (DB() if a.write else None); syms = [s for s in active_symbols(db, 'yahoo') if s['sym'].startswith('EQ.')]
    if getattr(a, 'only', None): keep = set(a.only.split(',')); syms = [s for s in syms if s['ticker'] in keep or s['sym'] in keep]
    if limit: syms = syms[:limit]
    by_t = {s['ticker']: s['sym'] for s in syms}; errs = []
    try: got = yahoo.fundamentals(list(by_t), on_error=lambda t, e: errs.append((t, str(e)[:40])))
    except Blocked as e:
        if db: db.status('fundamentals', False, e, 0, len(by_t))
        sys.exit(str(e))
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    rows = [dict(sym=by_t[t], data=g['data'], ts=now) for t, g in got.items()]
    print(f'{len(got)}/{len(by_t)} fondamentaux, {len(errs)} erreurs', errs[:5])
    if not a.write:
        for r in rows[:6]: print(' ', r['sym'], r['data'])
        return
    db.upsert('market_fundamentals', rows, 'sym')
    dom = [dict(sym=by_t[t], domain=g['domain']) for t, g in got.items() if g['domain']]
    for r in dom: db._req('PATCH', f"market_symbols?sym=eq.{r['sym']}&domain=is.null", {'domain': r['domain']})
    db.status('fundamentals', len(got) > 0, errs[0] if errs else None, len(got), len(errs))

def cmd_hist_official(a, db=None):
    """Historiques journaliers des taux officiels (Trésor US, BCE, NY Fed) → market_hist (1M, 3M, 1A, 5A ; pas d'intraday)."""
    db = db or (DB() if a.write else None); now = dt.datetime.now(dt.timezone.utc); notes = []; full = {}
    DAYS = {'1M': 31, '3M': 93, '1A': 366, '5A': 1830}
    try:
        tr = official.treasury_hist(DAYS['5A'])
        for s in [x for x in universe.build() if x['provider'] == 'treasury']:
            if s['ticker'] in tr: full[s['sym']] = tr[s['ticker']]
    except Exception as e: notes.append(f'treasury KO {str(e)[:40]}')
    for s in [x for x in universe.build() if x['provider'] == 'ecb' and x['sym'].startswith('GOV.EA.')]:
        try: full[s['sym']] = official.ecb_curve_hist(s['sym'].rsplit('.', 1)[1], DAYS['5A'])
        except Exception as e: notes.append(f"{s['sym']} KO {str(e)[:30]}")
    for sym, fn in (('RATE.ESTR', official.ecb_estr_hist), ('RATE.DFR', official.ecb_dfr_hist), ('RATE.SOFR', official.nyfed_sofr_hist)):
        try:
            o = fn(DAYS['5A'])
            if sym == 'RATE.DFR' and o:                                                    # taux en escalier : valeur reportée chaque jour jusqu'à aujourd'hui
                d0, ch, cur, dense = dt.date.fromisoformat(o[0][0]), dict(o), o[0][1], []
                for i in range((dt.date.today() - d0).days + 1):
                    d = (d0 + dt.timedelta(days=i)).isoformat(); cur = ch.get(d, cur); dense.append((d, cur))
                o = dense
            full[sym] = o
        except Exception as e: notes.append(f'{sym} KO {str(e)[:30]}')
    for s in [x for x in universe.build() if x['provider'] in ('bundesbank', 'boe', 'fred', 'boc', 'mof', 'bdf', 'bis')]:
        try:
            o = official.series_for(s['sym'], s['ticker'], s['provider'], DAYS['5A'])
            if o: full[s['sym']] = o
        except Exception as e: notes.append(f"{s['sym']} KO {str(e)[:30]}")
    rows = []
    for sym, o in full.items():
        for per, days in DAYS.items():
            lim = (now.date() - dt.timedelta(days=days)).isoformat(); sub = [x for x in o if x[0] >= lim]
            if per == '5A': sub = sub[::-1][::5][::-1]                                           # hebdomadaire, dernier point conservé
            if len(sub) < 2: continue
            rows.append(dict(sym=sym, per=per, t=[int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp()) for d, _ in sub],
                             v=[v for _, v in sub], ts=now.isoformat()))
    print(len(rows), 'séries officielles ;', '; '.join(notes) or 'ok')
    if a.write and rows: db.upsert('market_hist', rows, 'sym,per'); db.status('hist_official', True, notes[0] if notes else None, len(full), len(notes))

def cmd_tick(a):
    """Une passe unique (GitHub Actions, toutes les 15 min). Cotations à chaque passe ; le reste selon l'âge de la dernière réussite
    (market_status) : taux + news > 55 min, historiques courts > 55 min, longs > 20 h. Robuste aux retards du planificateur."""
    db = DB(); a.write = True; now = dt.datetime.now(dt.timezone.utc)
    status = db.select('market_status?select=provider,last_ok,last_error_at')
    last = {r['provider']: r.get('last_ok') for r in status}
    tried = {r['provider']: max(filter(None, (r.get('last_ok'), r.get('last_error_at'))), key=dt.datetime.fromisoformat, default=None) for r in status}
    def stale(p, minutes, seen=last):
        v = seen.get(p)
        return not v or (now - dt.datetime.fromisoformat(v)).total_seconds() > minutes * 60
    cmd_new_symbols(a, db)
    cmd_quotes(a, db)
    if stale('treasury', 55): cmd_yields(a, db)
    if stale('rss', 55): cmd_news(a, db)
    if stale('coingecko', 9, tried):
        try: cmd_crypto(a, db)
        except SystemExit as e: print('crypto ignorée :', e)
    if stale('logos', 9, tried):
        try: cmd_logos(a, db)
        except SystemExit as e: print('logos ignorés :', e)
    if stale('onchain', 55, tried):
        try: cmd_onchain(a, db)
        except SystemExit as e: print('on-chain ignoré :', e)
    if stale('news_yahoo', 25):
        try: cmd_news_market(a, db)
        except SystemExit as e: print('actualités de marché ignorées :', e)
    if stale('finnhub', 55): cmd_news_finnhub(a, db)
    if stale('marketaux', 55): cmd_news_marketaux(a, db)            # ≤ 48 requêtes/jour sur 100
    if stale('calendar', 175, tried): cmd_calendar(a, db)           # flux non officiel : une lecture toutes les 3 h au plus, échec compris
    if stale('hist_short', 55): a.pers = '1J,1S'; cmd_hist(a, db); db.status('hist_short', True)
    if stale('hist_long', 20 * 60): a.pers = '1M,3M,1A,5A'; cmd_hist(a, db); db.status('hist_long', True)
    if stale('hist_official', 20 * 60):
        try: cmd_hist_official(a, db)
        except SystemExit as e: print('historiques officiels ignorés :', e)
    if stale('fundamentals', 20 * 60):
        try: cmd_fundamentals(a, db)
        except SystemExit as e: print('fondamentaux ignorés :', e)

def cmd_run(a):
    """Boucle pour un serveur toujours allumé : une passe (tick) toutes les 5 min en semaine 6 h–22 h UTC, sinon toutes les 30 min.
    Reprise automatique sur erreur (Yahoo bloque, réseau, Supabase)."""
    print('ingestion en boucle (Ctrl+C pour arrêter)', flush=True); fails = 0
    while True:
        t0 = time.time(); now = dt.datetime.now(dt.timezone.utc); live = now.weekday() < 5 and 6 <= now.hour < 22
        try: cmd_tick(a); fails = 0
        except SystemExit as e: fails += 1; print('passe interrompue :', e, flush=True)
        except Exception as e: fails += 1; print('erreur :', repr(e)[:200], flush=True)
        wait = (300 if live else 1800) * (1 + min(fails, 4))      # backoff : 5, 10, 15, 20, 25 min en cas d'échecs répétés
        time.sleep(max(30, wait - (time.time() - t0)))

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('cmd', choices=['verify','seed','crypto','onchain','logos','new_symbols','quotes','hist','yields','news','fundamentals','hist_official','news_market','news_finnhub','news_marketaux','calendar','tick','run'])
    p.add_argument('--only', default=''); p.add_argument('--limit', type=int, default=20)
    p.add_argument('--write', action='store_true'); p.add_argument('--pers', default='1J,1S,1M,3M,1A,5A'); a = p.parse_args()
    globals()['cmd_' + a.cmd](a)
