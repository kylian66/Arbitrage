"""Flux RSS publics (titres + lien uniquement, pas de texte intégral)."""
import hashlib, datetime as dt, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from .http import get
FEEDS = [
  ('BCE',   'https://www.ecb.europa.eu/rss/press.xml',  'Banques centrales', 2),
  ('Fed',   'https://www.federalreserve.gov/feeds/press_all.xml', 'Banques centrales', 2),
  ('Yahoo Finance', 'https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EFCHI,%5EGDAXI&region=US&lang=en-US', 'Marchés', 1),
]
def _ts(s):
    try: return parsedate_to_datetime(s).astimezone(dt.timezone.utc)
    except Exception:
        try: return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        except Exception: return dt.datetime.now(dt.timezone.utc)
def fetch(limit=15):
    out = []
    for src, url, tag, imp in FEEDS:
        try:
            root = ET.fromstring(get(url, timeout=20))
            items = root.findall('.//item') or root.findall('.//{http://purl.org/rss/1.0/}item')
            for it in items[:limit]:
                g = lambda n: (it.findtext(n) or it.findtext('{http://purl.org/rss/1.0/}'+n) or '').strip()
                title, link = g('title'), g('link')
                if not title: continue
                d = g('pubDate') or g('date') or g('{http://purl.org/dc/elements/1.1/}date')
                out.append(dict(id=hashlib.sha1((link or title).encode()).hexdigest()[:16], ts=_ts(d).isoformat(), title=title[:300],
                                url=link or None, src=src, tag=tag, imp=imp))
        except Exception as e:
            out.append({'_error': f'{src}: {e}'})
    return out
