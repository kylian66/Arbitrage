"""Sources officielles : Trésor US (courbe), BCE (courbe AAA zone euro, €STR, taux de dépôt), NY Fed (SOFR)."""
import csv, io, json, urllib.error, datetime as dt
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


# ───────── Bundesbank (rendements Bund, journaliers) et Banque d'Angleterre (gilts, SONIA, Bank Rate) ─────────
import re
BBK = 'D.I.ZST.ZI.EUR.S1311.B.A604.{m}.R.A.A._Z._Z.A'
def bundesbank_series(mat, days):
    """mat : '1Y'…'30Y' → [(YYYY-MM-DD, rendement %)] ; lignes « Kein Wert vorhanden » ignorées."""
    code = BBK.format(m=f'R{int(mat[:-1]):02d}XX')
    txt = get(f'https://api.statistiken.bundesbank.de/rest/data/BBSIS/{code}?startPeriod={_since(days)}&format=csv', timeout=40)
    out = []
    for l in txt.splitlines():
        m = re.match(r'(\d{4}-\d\d-\d\d);(-?\d[\d,.]*)', l)
        if m: out.append((m.group(1), float(m.group(2).replace(',', '.'))))
    return out

def boe_series(code, days):
    """code : IUDSOIA (SONIA), IUDBEDR (Bank Rate), IUDSNPY/IUDMNPY/IUDLNPY (gilt 5/10/20 ans, rendement au pair)."""
    d0 = dt.date.today() - dt.timedelta(days=days)
    url = ('https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom='
           f'{d0.strftime("%d/%b/%Y")}&Dateto=now&SeriesCodes={code}&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N')
    out = []
    for l in get(url, timeout=40).splitlines():
        m = re.match(r'(\d{1,2} \w{3} \d{4}),([\d.\-]+)', l.strip())
        if m: out.append((dt.datetime.strptime(m.group(1), '%d %b %Y').date().isoformat(), float(m.group(2))))
    return out

def series_for(sym, ticker, provider, days):
    """Série journalière [(date, valeur)] d'un symbole officiel, tous fournisseurs confondus (None si non géré)."""
    if provider == 'bundesbank': return bundesbank_series(sym.rsplit('.', 1)[1], days)
    if provider == 'boe': return boe_series(ticker, days)
    if provider == 'bis':
        from . import bis
        return bis.series(ticker, days)
    if provider == 'boc': return boc_series(ticker, days)
    if provider == 'bdf': return bdf_series(sym.rsplit('.', 1)[1], days)
    if provider == 'mof': return mof_series(sym.rsplit('.', 1)[1], days)
    if provider == 'fred':
        from . import fred
        return fred.series(sym, ticker, days)
    return None


# ───────── Banque du Canada (Valet) et Ministère des Finances du Japon (JGB) : rendements souverains quotidiens ─────────
def boc_series(series_id, days):
    d0 = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    obs = get_json(f'https://www.bankofcanada.ca/valet/observations/{series_id}/json?start_date={d0}', timeout=40)['observations']
    return [(o['d'], float(o[series_id]['v'])) for o in obs if o.get(series_id, {}).get('v') not in (None, '')]

_JP = {}
def _jp_rows(url):
    if url not in _JP:
        _JP[url] = get(url, timeout=60, raw=True).decode('cp932', 'replace').splitlines()
    return _JP[url]
def mof_series(mat, days):
    """Courbe JGB (1Y…40Y). Fichier du mois courant ; si days > 25, on ajoute l'historique complet. Dates « YYYY/M/D »."""
    base = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/'
    files = [base + 'jgbcme.csv'] + ([base + 'historical/jgbcme_all.csv'] if days > 25 else [])
    out, lim = {}, (dt.date.today() - dt.timedelta(days=days)).isoformat()
    for u in files:
        lines = _jp_rows(u); cols = next(l for l in lines if l.startswith('Date,')).split(',')
        j = cols.index(mat)
        for l in lines:
            m = re.match(r'(\d{4})/(\d+)/(\d+),', l)
            if not m: continue
            v = l.split(',')[j].strip()
            if v in ('', '-'): continue
            d = f'{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
            if d >= lim: out[d] = float(v)
    return sorted(out.items())


# ───────── Banque de France (Webstat) : TEC = taux de l'échéance constante des OAT, quotidien ─────────
def bdf_series(mat, days):
    """mat : '1Y'…'30Y' → [(YYYY-MM-DD, taux %)]. Clé gratuite du portail Webstat : BDF_KEY (en-tête Authorization: Apikey)."""
    import os, urllib.request, urllib.parse
    key = os.environ.get('BDF_KEY', '').strip()
    if not key: raise RuntimeError('BDF_KEY absente')
    sk = f'FM.D.FR.EUR.FR2.BB.FRMOYTEC{int(mat[:-1])}.HSTA'
    where = urllib.parse.quote(f"series_key=\"{sk}\" and time_period_start>=date'{_since(days)}'")
    u = ('https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets/observations/exports/json'
         f'?select=time_period_start,obs_value&where={where}&order_by=time_period_start')
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'Apikey ' + key}), timeout=60) as r: rows = json.load(r)
    except urllib.error.HTTPError as e: raise RuntimeError(f'Webstat HTTP {e.code}') from None      # l'erreur brute pourrait citer la clé
    return [(x['time_period_start'], float(x['obs_value'])) for x in rows if x.get('obs_value') is not None]
