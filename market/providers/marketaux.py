"""Marketaux (plan gratuit : 100 requêtes/jour, 3 articles par requête) : presse française et actualités des valeurs européennes.
Clé MARKETAUX_KEY (paramètre d'URL imposé par l'API : l'URL n'est jamais affichée). Titre, éditeur, date, lien uniquement."""
import os, json, datetime as dt, urllib.request, urllib.error, urllib.parse
from .http import Blocked
from .tag import item

def _get(**params):
    key = os.environ.get('MARKETAUX_KEY', '').strip()
    if not key: raise RuntimeError('MARKETAUX_KEY absente')
    url = 'https://api.marketaux.com/v1/news/all?' + urllib.parse.urlencode(dict(params, api_token=key))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'arbitrage-ingest/1.0'}), timeout=30) as f:
            return json.load(f).get('data', [])
    except urllib.error.HTTPError as e:
        if e.code in (402, 429): raise Blocked(f'Marketaux : quota atteint ({e.code})') from None
        raise RuntimeError(f'Marketaux HTTP {e.code}') from None

def _fix(s):
    """Certains éditeurs renvoient de l'UTF-8 lu comme du latin-1 (« HermÃ¨s »)."""
    if 'Ã' not in s and 'â€' not in s: return s
    t = s.replace('Ã ', 'Ã\xa0 ')                        # « à » : son second octet (espace insécable) est souvent remplacé par une espace
    for enc in ('latin-1', 'cp1252'):
        try: return t.encode(enc).decode('utf-8')
        except UnicodeError: pass
    return s

def _item(a, sym):
    try: ts = dt.datetime.fromisoformat(a['published_at'].replace('Z', '+00:00'))
    except (KeyError, ValueError): return None
    return item(a.get('url'), _fix(a.get('title') or ''), ts, a.get('source') or 'Marketaux', sym)

def _since(hours): return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M')

def french(companies):
    """1 requête : presse financière en français. Rattaché à une société seulement si le titre la nomme."""
    out = []
    for a in _get(countries='fr', language='fr', published_after=_since(48), limit=3):
        title = _fix(a.get('title') or '')
        out.append(_item(a, next((sym for _t, sym, rx in companies if rx.search(title)), None)))
    return [x for x in out if x]

def companies_news(batch):
    """1 requête pour un lot de valeurs [(ticker, symbole interne, motif du nom)]. La reconnaissance d'entités de Marketaux est bruitée :
    un titre qui ne nomme aucune société du lot est écarté."""
    out = []
    for a in _get(symbols=','.join(t for t, _s, _r in batch), filter_entities='true', language='en,fr', published_after=_since(72), limit=3):
        title = _fix(a.get('title') or '')
        sym = next((sym for _t, sym, rx in batch if rx.search(title)), None)
        if sym: out.append(_item(a, sym))
    return [x for x in out if x]
