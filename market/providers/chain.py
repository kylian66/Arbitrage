"""Données on-chain et DeFi « lentes » : réseau Bitcoin (mempool.space), TVL et stablecoins (DefiLlama), liste des ETF crypto (cotés via Yahoo).
Sources publiques sans clé ; chacune échoue séparément. Montants en milliards de dollars, hashrate en EH/s, difficulté en T."""
import datetime as dt
from .http import get_json

UA = {'User-Agent': 'arbitrage-ingest/1.0'}
MEMPOOL = 'https://mempool.space/api'
LLAMA = 'https://api.llama.fi'
STABLE = 'https://stablecoins.llama.fi'
# ETF crypto américains (cotés par Yahoo comme les autres symboles) : symbole ETF.<TICKER>
ETFS = [('IBIT', 'iShares Bitcoin Trust'), ('FBTC', 'Fidelity Wise Origin Bitcoin'), ('BITB', 'Bitwise Bitcoin ETF'), ('ARKB', 'ARK 21Shares Bitcoin ETF'),
        ('GBTC', 'Grayscale Bitcoin Trust'), ('ETHA', 'iShares Ethereum Trust'), ('FETH', 'Fidelity Ethereum Fund'), ('ETHE', 'Grayscale Ethereum Trust')]
PERS = (('1M', 31), ('3M', 93), ('1A', 365))


def _get(url): return get_json(url, headers=UA, timeout=30)


def hist_rows(points):
    """[(timestamp s, valeur)] du plus ancien au plus récent → {période: (t, v)} (1M, 3M, 1A) ; périodes à moins de 2 points ignorées."""
    out = {}
    for per, n in PERS:
        part = points[-n:]
        if len(part) > 1: out[per] = ([t for t, _ in part], [v for _, v in part])
    return out


def parse_hashrate(raw):
    """/mining/hashrate/1y → [(ts, EH/s)]"""
    return [(int(r['timestamp']), r['avgHashrate'] / 1e18) for r in raw.get('hashrates') or [] if r.get('avgHashrate')]


def bitcoin():
    """→ dict : hash=(EH/s, veille, historique), diff=(T, précédente, données), fee=(sat/vB, données), memp=(nb tx, données)."""
    hr = _get(f'{MEMPOOL}/v1/mining/hashrate/1y'); adj = _get(f'{MEMPOOL}/v1/difficulty-adjustment')
    fees = _get(f'{MEMPOOL}/v1/fees/recommended'); mp = _get(f'{MEMPOOL}/mempool'); tip = _get(f'{MEMPOOL}/blocks/tip/height')
    pts = parse_hashrate(hr); cur = hr.get('currentHashrate'); diff = hr.get('currentDifficulty')
    out = {}
    if cur: out['hash'] = (cur / 1e18, pts[-1][1] if pts else None, hist_rows(pts))
    if diff:
        prev = diff / (1 + adj['previousRetarget'] / 100) if adj.get('previousRetarget') is not None else None
        out['diff'] = (diff / 1e12, prev / 1e12 if prev else None,
                       {k: v for k, v in (('progress', adj.get('progressPercent')), ('change', adj.get('difficultyChange')), ('blocks', adj.get('remainingBlocks')),
                                          ('eta', adj.get('estimatedRetargetDate')), ('height', tip if isinstance(tip, int) else None)) if v is not None})
    if fees.get('fastestFee') is not None: out['fee'] = (fees['fastestFee'], {'hour': fees.get('hourFee'), 'economy': fees.get('economyFee')})
    if mp.get('count') is not None: out['memp'] = (mp['count'], {'vsize': round(mp['vsize'] / 1e6, 2)} if mp.get('vsize') else {})
    return out


def defi():
    """→ dict : tvl=(Md$, veille, historique), chains=[(nom, Md$)], stable=(Md$, veille, historique), top=[(symbole, Md$, veille, 7 jours)]."""
    out = {}
    h = _get(f'{LLAMA}/v2/historicalChainTvl'); pts = [(int(r['date']), r['tvl'] / 1e9) for r in h if r.get('tvl')]
    if len(pts) > 1: out['tvl'] = (pts[-1][1], pts[-2][1], hist_rows(pts))
    ch = sorted(_get(f'{LLAMA}/v2/chains'), key=lambda x: -(x.get('tvl') or 0))[:12]
    out['chains'] = [(c['name'], c['tvl'] / 1e9) for c in ch if c.get('tvl')]
    sc = _get(f'{STABLE}/stablecoincharts/all'); sp = []
    for r in sc:
        v = (r.get('totalCirculating') or {}).get('peggedUSD')
        if v: sp.append((int(r['date']), v / 1e9))
    if len(sp) > 1: out['stable'] = (sp[-1][1], sp[-2][1], hist_rows(sp))
    top = []
    for a in _get(f'{STABLE}/stablecoins?includePrices=false').get('peggedAssets') or []:
        if a.get('pegType') != 'peggedUSD': continue
        g = lambda k: (a.get(k) or {}).get('peggedUSD')
        if g('circulating'): top.append((a['symbol'], g('circulating') / 1e9, (g('circulatingPrevDay') or 0) / 1e9 or None, (g('circulatingPrevWeek') or 0) / 1e9 or None))
    out['top'] = sorted(top, key=lambda x: -x[1])[:8]
    return out
