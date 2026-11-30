"""Format commun des titres de market_news."""
import hashlib

def item(url, title, ts, src, sym=None):
    title, url = ' '.join((title or '').split()), (url or '').strip()
    if not (title and url.startswith('http')): return None
    return dict(id=hashlib.sha1(url.encode()).hexdigest()[:16], ts=ts.isoformat(), title=title[:300], url=url, src=src[:40],
                tag='Marchés', imp=1, sym=sym)

def dedupe(items):
    """Un seul titre par adresse et par intitulé ; la version rattachée à une société est préférée."""
    out = {}
    for i in sorted(items, key=lambda i: i['sym'] is None):
        k = i['title'].lower()
        if k not in out and all(o['id'] != i['id'] for o in out.values()): out[k] = i
    return list(out.values())
