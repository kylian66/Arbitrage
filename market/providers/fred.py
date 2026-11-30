"""FRED (Réserve fédérale de St. Louis) : OAS crédit ICE BofA, points morts d'inflation US, fed funds. Clé gratuite : FRED_KEY (env / .env)."""
import os, json, datetime as dt, urllib.request, urllib.error, urllib.parse

# symbole interne → (série FRED, facteur) ; OAS publiés en % → ×100 pour des points de base
SERIES = {
    'CRD.OASHY':  ('BAMLH0A0HYM2', 100, 'OAS High Yield US (ICE BofA)', 'spr'),
    'CRD.OASIG':  ('BAMLC0A0CM', 100, 'OAS Investment Grade US (ICE BofA)', 'spr'),
    'CRD.OASBBB': ('BAMLC0A4CBBB', 100, 'OAS BBB US (ICE BofA)', 'spr'),
    'CRD.OASEHY': ('BAMLHE00EHYIOAS', 100, 'OAS High Yield euro (ICE BofA)', 'spr'),
    'BE.US.5Y':   ('T5YIE', 1, 'États-Unis 5A', 'yld'),
    'BE.US.10Y':  ('T10YIE', 1, 'États-Unis 10A', 'yld'),
    'RATE.FED':   ('DFEDTARU', 1, 'Fed funds (haut de fourchette)', 'rate'),
}

def series(sym, ticker, days):
    """[(YYYY-MM-DD, valeur)] triée par date ; observations manquantes (« . ») ignorées."""
    key = os.environ.get('FRED_KEY', '').strip()
    if not key: raise RuntimeError('FRED_KEY absente')
    k = SERIES[sym][1]
    q = urllib.parse.urlencode(dict(series_id=ticker, api_key=key, file_type='json', observation_start=(dt.date.today() - dt.timedelta(days=days)).isoformat()))
    try:
        with urllib.request.urlopen(f'https://api.stlouisfed.org/fred/series/observations?{q}', timeout=40) as r: obs = json.load(r)['observations']
    except urllib.error.HTTPError as e: raise RuntimeError(f'FRED HTTP {e.code}') from None      # le message d'URL contient la clé : on ne le propage pas
    return [(o['date'], round(float(o['value']) * k, 4)) for o in obs if o['value'] not in ('.', '')]
