"""Finnhub (plan gratuit : 60 appels/min, valeurs américaines seulement) : titres par société et titres de marché.
Clé FINNHUB_KEY envoyée en en-tête (jamais dans l'URL). Titre, éditeur, date, lien uniquement."""
import os, json, time, datetime as dt, urllib.request, urllib.error
from .http import Blocked
from .tag import item

def _get(path):
    key = os.environ.get('FINNHUB_KEY', '').strip()
    if not key: raise RuntimeError('FINNHUB_KEY absente')
    r = urllib.request.Request('https://finnhub.io/api/v1/' + path, headers={'X-Finnhub-Token': key, 'User-Agent': 'arbitrage-ingest/1.0'})
    try:
        with urllib.request.urlopen(r, timeout=30) as f: return json.load(f)
    except urllib.error.HTTPError as e:
        if e.code == 429: raise Blocked('Finnhub : quota atteint (429)') from None
        raise RuntimeError(f'Finnhub HTTP {e.code}') from None

def _item(a, sym):
    if not (a.get('datetime') and a.get('url')): return None
    return item(a['url'], a.get('headline'), dt.datetime.fromtimestamp(a['datetime'], dt.timezone.utc), a.get('source') or 'Finnhub', sym)

def market(limit=25):
    """Titres généraux de marché."""
    return [x for x in (_item(a, None) for a in _get('news?category=general')[:limit]) if x]

def company(companies, per=2, hours=36, delay=1.1, on_error=None):
    """companies : [(ticker, symbole interne, motif du nom)]. Finnhub classe sous une société des articles qui en citent d'autres :
    seuls les titres qui la nomment sont gardés."""
    today = dt.date.today(); since = time.time() - hours * 3600; out = []
    for tk, sym, rx in companies:
        try:
            arts = _get(f'company-news?symbol={tk}&from={today - dt.timedelta(days=2)}&to={today}')
            hit = [a for a in arts if a.get('datetime', 0) >= since and rx.search(a.get('headline') or '')]
            hit.sort(key=lambda a: a['datetime'], reverse=True)
            out += [x for x in (_item(a, sym) for a in hit[:per]) if x]
        except Blocked: raise
        except Exception as e:
            if on_error: on_error(tk, e)
        time.sleep(delay)
    return out
