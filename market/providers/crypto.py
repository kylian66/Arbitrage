"""Données crypto « lentes » : CoinGecko (top 50, capitalisations, dominance) et alternative.me (Fear & Greed).
Les cours en direct sont lus par le navigateur (OKX) ; ici on alimente le cache qui sert de liste, de repli et d'agrégats.
Clé CoinGecko Demo : variable COINGECKO_KEY (sans clé, l'accès public reste possible mais très limité)."""
import os, re, datetime as dt
from .http import get_json

UA = {'User-Agent': 'arbitrage-ingest/1.0'}
GECKO = 'https://api.coingecko.com/api/v3'
FNG_URL = 'https://api.alternative.me/fng/'
TOP = 50
# stablecoins, jetons indexés sur un actif réel ou « emballés » : sans intérêt pour un tableau de cours
EXCLUDE = {'USDT', 'USDC', 'USDS', 'USDE', 'DAI', 'USD1', 'USDG', 'PYUSD', 'RLUSD', 'USDY', 'USYC', 'USDF', 'USDD', 'BFUSD', 'USDGO', 'OUSD', 'U',
           'FDUSD', 'TUSD', 'EURC', 'XAUT', 'PAXG', 'BUIDL', 'WBTC', 'WBT', 'STETH', 'WSTETH', 'WETH', 'WEETH', 'CBBTC'}


def _gecko(path):
    h = dict(UA)
    if os.environ.get('COINGECKO_KEY'): h['x-cg-demo-api-key'] = os.environ['COINGECKO_KEY']
    return get_json(GECKO + path, headers=h, timeout=30)


def _ts(s):
    try: return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).isoformat()
    except (AttributeError, ValueError): return None


def parse_coins(raw, top=TOP):
    """Réponse /coins/markets → les `top` premières cryptos (hors stablecoins et jetons adossés), un seul actif par ticker."""
    out, seen = [], set()
    for c in raw:
        tk = (c.get('symbol') or '').upper()
        px = c.get('current_price')
        if not re.fullmatch(r'[A-Z0-9]{1,12}', tk) or tk in EXCLUDE or tk in seen or not px or not c.get('id'): continue
        seen.add(tk)
        chg = c.get('price_change_24h')
        data = {k: v for k, v in (('rank', c.get('market_cap_rank')), ('mcap', round(c['market_cap'] / 1e9, 3) if c.get('market_cap') else None),
                                  ('vol', round(c['total_volume'] / 1e9, 3) if c.get('total_volume') else None),
                                  ('chg7d', c.get('price_change_percentage_7d_in_currency')), ('img', c.get('image'))) if v is not None}
        out.append(dict(sym='CX.' + tk, ticker=c['id'], name=(c.get('name') or tk)[:60], last=px, prev_close=px - chg if chg is not None else None,
                        hi=c.get('high_24h'), lo=c.get('low_24h'), src_ts=_ts(c.get('last_updated')), data=data))
        if len(out) >= top: break
    return out


def coins():
    return parse_coins(_gecko('/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&price_change_percentage=7d'))


def attach(items, coins):
    """Rattache un titre à une crypto du top 50 s'il la nomme (nom propre ou ticker de 3 lettres et plus, casse respectée) ; sinon sym = None.
    Le nom le plus long l'emporte (« Bitcoin Cash » avant « Bitcoin »), puis la première mention du titre."""
    pats = []
    for c in coins:
        tk = c['sym'][3:]; words = [c['name']] + ([tk] if len(tk) >= 3 else [])
        pats += [(len(w), re.compile(r'(?<![\w&])' + re.escape(w) + r'(?![\w&])'), c['sym']) for w in words if w]
    for it in items:
        best = None
        for ln, rx, sym in pats:
            m = rx.search(it['title'])
            if m and (best is None or ln > best[0] or (ln == best[0] and m.start() < best[1])): best = (ln, m.start(), sym)
        it['sym'] = best[2] if best else None
    return items


def parse_global(raw):
    """→ {symbole: (nom, valeur, valeur de la veille ou None)}. Montants en milliards de dollars."""
    d = raw.get('data') or {}
    cap, vol, dom = (d.get('total_market_cap') or {}).get('usd'), (d.get('total_volume') or {}).get('usd'), d.get('market_cap_percentage') or {}
    out = {}
    if cap:
        chg = d.get('market_cap_change_percentage_24h_usd')
        out['CXG.CAP'] = ('Capitalisation crypto totale', cap / 1e9, cap / 1e9 / (1 + chg / 100) if chg is not None else None)
    if vol: out['CXG.VOL'] = ('Volume crypto 24 h', vol / 1e9, None)
    for sym, k, name in (('CXG.BTCD', 'btc', 'Dominance Bitcoin'), ('CXG.ETHD', 'eth', 'Dominance Ethereum')):
        if dom.get(k): out[sym] = (name, dom[k], None)
    return out


def global_():
    return parse_global(_gecko('/global'))


def parse_fng(raw):
    """→ [(timestamp, valeur 0-100)] du plus ancien au plus récent."""
    out = []
    for r in raw.get('data') or []:
        try: out.append((int(r['timestamp']), int(r['value'])))
        except (KeyError, TypeError, ValueError): continue
    return sorted(out)


def fear_greed(days=93):
    return parse_fng(get_json(f'{FNG_URL}?limit={days}', headers=UA, timeout=30))
