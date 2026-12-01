"""Taux directeurs : Banque des règlements internationaux (jeu WS_CBPOL, API publique sans clé).
Valeurs quotidiennes mais publiées avec quelques jours de retard ; la date de la donnée est conservée telle quelle.
Chine = Loan Prime Rate 1 an (définition BRI)."""
import csv, io, datetime as dt
from .http import get

AREAS = ('JP', 'CH', 'CA', 'AU', 'NZ', 'SE', 'NO', 'CN')
_CACHE = {}      # une seule requête pour toutes les banques d'une même passe


def parse(text):
    """CSV BRI → {zone: [(date, valeur)] trié} ; observations manquantes (vide, NaN) ignorées."""
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        try: v = float(r['OBS_VALUE'])
        except (KeyError, TypeError, ValueError): continue
        if v == v and r.get('REF_AREA') and r.get('TIME_PERIOD'):
            out.setdefault(r['REF_AREA'], []).append((r['TIME_PERIOD'], v))
    return {k: sorted(o) for k, o in out.items()}


def series(area, days):
    """[(YYYY-MM-DD, taux en %)] d'une zone. Fenêtre d'au moins 60 jours à cause du délai de publication."""
    days = max(days, 60)
    if days not in _CACHE:
        start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        _CACHE[days] = parse(get(f'https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.{"+".join(AREAS)}?startPeriod={start}&format=csv',
                                 headers={'User-Agent': 'arbitrage-ingest/1.0'}, timeout=60))
    return _CACHE[days].get(area, [])
