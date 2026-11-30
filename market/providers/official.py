"""Sources officielles : Trésor US (courbe), BCE (courbe AAA zone euro, €STR, taux de dépôt), NY Fed (SOFR)."""
import csv, io, datetime as dt
from .http import get, get_json

def treasury_curve(year=None):
    y = year or dt.date.today().year
    url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
           f'{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv')
    rows = list(csv.DictReader(io.StringIO(get(url, timeout=40))))
    if not rows: raise ValueError('courbe Trésor vide')
    return rows[0], rows[1] if len(rows) > 1 else None        # plus récent, veille

def _ecb_last(path, n=2):
    txt = get(f'https://data-api.ecb.europa.eu/service/data/{path}?lastNObservations={n}&format=csvdata', headers={'Accept': 'text/csv'})
    rows = list(csv.DictReader(io.StringIO(txt)))
    return [(r['TIME_PERIOD'], float(r['OBS_VALUE'])) for r in rows if r.get('OBS_VALUE')]

def ecb_curve(mat):                       # mat : '3M','6M','1Y'…'30Y'
    k = 'SR_' + (mat[:-1] + 'Y' if mat.endswith('Y') else mat)
    return _ecb_last(f'YC/B.U2.EUR.4F.G_N_A.SV_C_YM.{k}')
def ecb_estr():   return _ecb_last('EST/B.EU000A2X2A25.WT')
def ecb_dfr():    return _ecb_last('FM/B.U2.EUR.4F.KR.DFR.LEV')
def nyfed_sofr():
    r = get_json('https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json')['refRates']
    return [(x['effectiveDate'], float(x['percentRate'])) for x in reversed(r)]


# ───────── historiques (journaliers) ─────────
def _since(days): return (dt.date.today() - dt.timedelta(days=days)).isoformat()

def ecb_series(path, days):
    txt = get(f'https://data-api.ecb.europa.eu/service/data/{path}?startPeriod={_since(days)}&format=csvdata', headers={'Accept': 'text/csv'}, timeout=40)
    return [(r['TIME_PERIOD'], float(r['OBS_VALUE'])) for r in csv.DictReader(io.StringIO(txt)) if r.get('OBS_VALUE')]

def ecb_curve_hist(mat, days):
    return ecb_series('YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_' + (mat[:-1] + 'Y' if mat.endswith('Y') else mat), days)
def ecb_estr_hist(days): return ecb_series('EST/B.EU000A2X2A25.WT', days)
def ecb_dfr_hist(days):  return ecb_series('FM/B.U2.EUR.4F.KR.DFR.LEV', days)

def treasury_hist(days):
    """{colonne CSV: [(YYYY-MM-DD, taux)]} triée par date, en parcourant les années nécessaires."""
    out = {}
    for y in range(dt.date.today().year - days // 365, dt.date.today().year + 1):
        for r in treasury_curve_rows(y):
            d = dt.datetime.strptime(r['Date'], '%m/%d/%Y').date().isoformat()
            for k, v in r.items():
                if k != 'Date' and v not in (None, ''):
                    try: out.setdefault(k, {})[d] = float(v)
                    except ValueError: pass
    lim = _since(days)
    return {k: sorted((d, v) for d, v in m.items() if d >= lim) for k, m in out.items()}

def treasury_curve_rows(year):
    url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
           f'{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv')
    return list(csv.DictReader(io.StringIO(get(url, timeout=60))))

def nyfed_sofr_hist(days):
    r = get_json(f'https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate={_since(days)}&endDate={dt.date.today().isoformat()}', timeout=40)['refRates']
    return sorted((x['effectiveDate'], float(x['percentRate'])) for x in r if x.get('percentRate') is not None)
