"""Univers de départ : correspondance symbole interne (front) → ticker fournisseur.
Les tickers non listés ici ou rejetés par `verify` sont mis inactifs : le widget affichera « Disponible bientôt »."""
import re, pathlib

IDX = {'SPX':'^GSPC','NDX':'^NDX','DJI':'^DJI','RUT':'^RUT','CAC':'^FCHI','DAX':'^GDAXI','SX5E':'^STOXX50E','SXXP':'^STOXX',
       'UKX':'^FTSE','SMI':'^SSMI','NKY':'^N225','HSI':'^HSI','SHC':'000001.SS','IBEX':'^IBEX','MIB':'FTSEMIB.MI','AEX':'^AEX',
       'BEL':'^BFX','OMX':'^OMX','OBX':'OBX.OL','KOSPI':'^KS11','ASX':'^AXJO','TSX':'^GSPTSE','BVSP':'^BVSP','SENSEX':'^BSESN','NIFTY':'^NSEI'}
CMD = {'BRENT':'BZ=F','WTI':'CL=F','TTF':'TTF=F','HH':'NG=F','GOLD':'GC=F','SILVER':'SI=F','PLAT':'PL=F','COPPER':'HG=F','WHEAT':'ZW=F',
       'CORN':'ZC=F','PALL':'PA=F','ALU':'ALI=F','SOY':'ZS=F','SUGAR':'SB=F','COFFEE':'KC=F','COCOA':'CC=F','COTTON':'CT=F','CATTLE':'LE=F'}
VOL = {'VIX':'^VIX','VIX3M':'^VIX3M','VVIX':'^VVIX','MOVE':'^MOVE','VXN':'^VXN','VXEEM':'^VXEEM','SKEW':'^SKEW'}
# FX.<devise> = dollars US pour 1 unité de devise ; USDxxx=X est inversé à l'ingestion (cf. quotes)
FX = {'EUR':'EURUSD=X','JPY':'USDJPY=X','GBP':'GBPUSD=X','CHF':'USDCHF=X','CAD':'USDCAD=X','AUD':'AUDUSD=X','NZD':'NZDUSD=X',
      'SEK':'USDSEK=X','DKK':'USDDKK=X','NOK':'USDNOK=X','CNY':'USDCNY=X','MXN':'USDMXN=X','BRL':'USDBRL=X','ZAR':'USDZAR=X'}
# actions : suffixe par région ; exceptions (ticker interne → ticker Yahoo)
SUFFIX = {'US':'','FR':'.PA','DE':'.DE','UK':'.L'}
EXC = {'STM':'STMPA.PA','VOW3':'VOW3.DE','ASML':'ASML.AS','NESN':'NESN.SW','NOVN':'NOVN.SW','ROG':'RO.SW','UBSG':'UBSG.SW',
       'NOVO':'NOVO-B.CO','SANT':'SAN.MC','IBE':'IBE.MC','ITX':'ITX.MC','ENI':'ENI.MI','ISP':'ISP.MI','UCG':'UCG.MI','ENEL':'ENEL.MI',
       'PRX':'PRX.AS','INGA':'INGA.AS','ABI':'ABI.BR','ADYEN':'ADYEN.AS','VOLV':'VOLV-B.ST'}
DOMAIN = {}   # ticker → domaine (logo) : rempli depuis le front (table DOM) par load_front()

def load_front(path=None):
    """Lit CAT_RAW et DOM dans frontend/front.html (source actuelle du catalogue)."""
    p = pathlib.Path(path or pathlib.Path(__file__).resolve().parent.parent/'frontend'/'front.html')
    h = p.read_text(encoding='utf-8')
    rows = [l.split('|') for l in re.search(r"const CAT_RAW=`(.*?)`;", h, re.S).group(1).strip().split('\n')]
    dm = re.search(r"const DOM=Object\.fromEntries\(`(.*?)`", h, re.S)         # forme actuelle : « AAPL:apple.com MSFT:microsoft.com … »
    if dm: DOMAIN.update(dict(re.findall(r"([A-Z0-9.]+):([a-z0-9.-]+\.[a-z]+)", dm.group(1))))
    return rows

def build():
    """→ liste de dicts prêts pour market_symbols."""
    out = []
    def add(sym, ticker, provider, kind, name, **kw): out.append(dict(sym=sym, ticker=ticker, provider=provider, kind=kind, name=name, **kw))
    for k, t in IDX.items(): add('IDX.'+k, t, 'yahoo', 'px', k)
    for k, t in CMD.items(): add('CMD.'+k, t, 'yahoo', 'px', k)
    for k, t in VOL.items(): add('VOL.'+k, t, 'yahoo', 'px', k)
    for k, t in FX.items():  add('FX.'+k, t, 'yahoo', 'px', k)
    for r in load_front():
        tk, name, sec, reg = r[:4]      # CAT_RAW : TICKER|Nom|secteur|région[|n]
        yt = EXC.get(tk) or tk + SUFFIX.get(reg, '')
        add('EQ.'+tk, yt, 'yahoo', 'px', name, sector=sec, region=reg, domain=DOMAIN.get(tk))   # pas de capitalisation ici : elle vient de market_fundamentals (réelle)
    # courbe des taux US (Trésor) et zone euro (BCE, courbe AAA)
    tr = {'3M':'3 Mo','6M':'6 Mo','1Y':'1 Yr','2Y':'2 Yr','3Y':'3 Yr','5Y':'5 Yr','7Y':'7 Yr','10Y':'10 Yr','20Y':'20 Yr','30Y':'30 Yr'}
    for m, col in tr.items():
        add(f'GOV.US.{m}', col, 'treasury', 'yld', f'États-Unis {m}', country='US')
        add(f'GOV.EA.{m}', 'SR_'+m, 'ecb', 'yld', f'Zone euro {m}', country='EA')
    # Allemagne (Bundesbank, rendements des Bund) et Royaume-Uni (Banque d'Angleterre : gilts au pair, SONIA, Bank Rate)
    for m in ('1Y','2Y','3Y','5Y','7Y','10Y','20Y','30Y'): add(f'GOV.DE.{m}', 'R'+m[:-1].zfill(2)+'XX', 'bundesbank', 'yld', f'Allemagne {m}', country='DE')
    for m, c in (('5Y','IUDSNPY'),('10Y','IUDMNPY'),('20Y','IUDLNPY')): add(f'GOV.GB.{m}', c, 'boe', 'yld', f'Royaume-Uni {m}', country='GB')
    # Canada (Banque du Canada, Valet) et Japon (Ministère des Finances) : rendements quotidiens officiels
    for m, c in (('2Y','2YR'),('3Y','3YR'),('5Y','5YR'),('7Y','7YR'),('10Y','10YR')): add(f'GOV.CA.{m}', f'BD.CDN.{c}.DQ.YLD', 'boc', 'yld', f'Canada {m}', country='CA')
    for m in ('1Y','2Y','3Y','5Y','7Y','10Y','20Y','30Y'): add(f'GOV.JP.{m}', m, 'mof', 'yld', f'Japon {m}', country='JP')
    # France : TEC (taux de l'échéance constante des OAT), Banque de France (clé BDF_KEY)
    for m in ('1Y','2Y','3Y','5Y','7Y','10Y','20Y','30Y'): add(f'GOV.FR.{m}', f'TEC{m[:-1]}', 'bdf', 'yld', f'France {m}', country='FR')
    add('RATE.SONIA', 'IUDSOIA', 'boe', 'rate', 'SONIA', country='GB')
    add('RATE.BOE', 'IUDBEDR', 'boe', 'rate', "Taux directeur BoE", country='GB')
    # FRED : crédit (OAS), points morts d'inflation US, fed funds (clé FRED_KEY ; sans clé les séries restent vides → « bientôt »)
    from providers.fred import SERIES as FR
    for sym, (sid, _k, name, kind) in FR.items(): add(sym, sid, 'fred', kind, name, country=('US' if sym.split('.')[0] != 'CRD' else None))
    # taux courts / directeurs
    add('RATE.SOFR', 'SOFR', 'nyfed', 'rate', 'SOFR', country='US')
    add('RATE.ESTR', 'ESTR', 'ecb', 'rate', '€STR', country='EA')
    add('RATE.DFR', 'DFR', 'ecb', 'rate', 'Taux de dépôt BCE', country='EA')
    for sym, area, name in BIS_RATES: add(sym, area, 'bis', 'rate', name, country=area)
    return out


# Taux directeurs sans autre source branchée (Banque des règlements internationaux) : (symbole interne, zone BRI, nom)
BIS_RATES = (('RATE.BOJ', 'JP', 'Taux directeur BoJ'), ('RATE.SNB', 'CH', 'Taux directeur BNS'), ('RATE.BOC', 'CA', 'Taux directeur BoC'),
             ('RATE.RBA', 'AU', 'Taux directeur RBA'), ('RATE.RBNZ', 'NZ', 'Taux directeur RBNZ'), ('RATE.RIKS', 'SE', 'Taux directeur Riksbank'),
             ('RATE.NORGES', 'NO', 'Taux directeur Norges Bank'), ('RATE.PBOC', 'CN', 'LPR 1 an (PBoC)'))


# Sujets d'actualité de marché : (ticker Yahoo, symbole interne, mots-clés qui rattachent un titre à l'instrument).
NEWS_TOPICS = [
    ('AAPL','EQ.AAPL',('apple','aapl','iphone')), ('MSFT','EQ.MSFT',('microsoft','msft')), ('NVDA','EQ.NVDA',('nvidia','nvda')),
    ('AMZN','EQ.AMZN',('amazon','amzn')), ('GOOGL','EQ.GOOGL',('google','alphabet','googl')), ('META','EQ.META',('meta platforms','meta ','zuckerberg')),
    ('TSLA','EQ.TSLA',('tesla','tsla')), ('JPM','EQ.JPM',('jpmorgan','jpm ','dimon')), ('MC.PA','EQ.MC',('lvmh','louis vuitton')),
    ('TTE.PA','EQ.TTE',('totalenergies',)), ('ASML.AS','EQ.ASML',('asml',)), ('SAP.DE','EQ.SAP',('sap ',)), ('SIE.DE','EQ.SIE',('siemens',)), ('SHEL.L','EQ.SHEL',('shell',)),
    ('^GSPC','IDX.SPX',('s&p 500','s&p500')), ('^NDX','IDX.NDX',('nasdaq',)), ('^FCHI','IDX.CAC',('cac 40','cac40')), ('^GDAXI','IDX.DAX',('dax',)),
    ('^FTSE','IDX.UKX',('ftse',)), ('^N225','IDX.NKY',('nikkei',)), ('^VIX','VOL.VIX',('vix',)),
    ('BZ=F','CMD.BRENT',('brent',)), ('GC=F','CMD.GOLD',('gold',)), ('EURUSD=X','FX.EUR',('euro ','eur/usd','eurusd')), ('^TNX',None,())]

def companies():
    """→ [(ticker Yahoo, symbole interne, motif du nom, région)] : sert à rattacher un titre d'actualité à une action (nom exact, casse respectée)."""
    alias = {'GOOGL': ('Google',), 'META': ('Facebook',), 'JPM': ('JP Morgan', 'JPMorgan Chase'), 'MC': ('Louis Vuitton',), 'MBG': ('Mercedes',),
             'VOW3': ('VW',), 'STLAP': ('Stellantis',), 'SANT': ('Santander',), 'ABI': ('Anheuser-Busch',), 'DHL': ('DHL',), 'OR': ("L’Oréal",)}
    out = []
    for r in load_front():
        tk, name, _sec, reg = r[:4]
        words = (name,) + alias.get(tk, ())
        rx = re.compile(r'(?<![\w&])(?:' + '|'.join(re.escape(w) for w in words) + r')(?![\w&])')
        out.append((EXC.get(tk) or tk + SUFFIX.get(reg, ''), 'EQ.' + tk, rx, reg))
    return out
