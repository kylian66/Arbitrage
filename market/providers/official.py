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
