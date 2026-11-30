"""Calendrier économique de la semaine en cours : flux JSON public nfs.faireconomy.media (sans clé).
Source NON officielle, conditions non publiées : usage privé, quelques lectures par jour. Si le flux refuse ou disparaît,
on s'arrête (aucun contournement) et le widget retombe sur « Disponible bientôt ». Pas de valeur publiée (« actual »)."""
import json, datetime as dt, urllib.request, urllib.error

URL = 'https://nfs.faireconomy.media/ff_calendar_thisweek.json'
CTRY = {'USD': 'US', 'EUR': 'EU', 'GBP': 'GB', 'JPY': 'JP', 'CHF': 'CH', 'CNY': 'CN', 'CAD': 'CA', 'AUD': 'AU', 'NZD': 'NZ', 'All': 'ALL'}
IMP = {'Low': 1, 'Medium': 2, 'High': 3}


def parse(raw):
    """→ lignes market_events, une par (heure, pays, titre). « actual » est omis pour ne pas écraser une saisie manuelle."""
    out = {}
    for e in raw:
        title, country = ' '.join((e.get('title') or '').split())[:200], CTRY.get(e.get('country'))
        try: at = dt.datetime.fromisoformat(e['date']).astimezone(dt.timezone.utc).isoformat()
        except (KeyError, TypeError, ValueError): continue
        if title and country:
            out[(at, country, title)] = dict(at=at, country=country, title=title, imp=IMP.get(e.get('impact'), 1),
                                             prev=e.get('previous') or None, fcst=e.get('forecast') or None)
    return list(out.values())


def week():
    r = urllib.request.Request(URL, headers={'User-Agent': 'arbitrage-ingest/1.0'})
    try:
        with urllib.request.urlopen(r, timeout=30) as f: return parse(json.load(f))
    except urllib.error.HTTPError as e: raise RuntimeError(f'faireconomy HTTP {e.code}') from None
