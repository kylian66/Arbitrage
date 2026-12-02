"""Logos d'entreprises et de cryptos : récupérés UNE fois, normalisés (WebP) puis rangés dans Supabase Storage ; ensuite le front ne lit que la base.
Sources sans interdiction de stockage : image fournie par CoinGecko (cryptos), icône du site officiel de l'entreprise, favicon Google en dernier recours.
`find` est la seule fonction à remplacer pour brancher un fournisseur licencié (logo.dev Pro, Brandfetch) avant toute vente.
Un site qui refuse le robot (403/429…) est simplement abandonné : aucun contournement."""
import io, hashlib, urllib.parse
from html.parser import HTMLParser
from PIL import Image
from .http import get

MIN_SIDE = 32          # en dessous : trop petit, on essaie une autre source
GOOD_SIDE = 120        # assez net : on arrête de chercher
MAX_BYTES = 20_000
_GLOBE = []            # empreinte de l'icône « globe » que Google renvoie quand un site n'a pas d'icône


def domain_of(url):
    """URL ou nom d'hôte → domaine sans « www. » ; None si invalide."""
    if not url: return None
    h = urllib.parse.urlparse(url if '//' in url else '//' + url).hostname
    return h[4:] if h and h.startswith('www.') else h


class _Icons(HTMLParser):
    def __init__(self):
        super().__init__(); self.found = []
    def handle_starttag(self, tag, attrs):
        if tag != 'link': return
        a = dict(attrs); rel = (a.get('rel') or '').lower().split(); href = (a.get('href') or '').strip()
        if not href or href.startswith('data:') or not ('icon' in rel or 'apple-touch-icon' in rel or 'apple-touch-icon-precomposed' in rel): return
        if href.split('?')[0].lower().endswith('.svg') or 'svg' in (a.get('type') or ''): return          # pas de rastérisation vectorielle
        size = 16
        for tok in (a.get('sizes') or '').lower().split():
            if 'x' in tok and tok.split('x')[0].isdigit(): size = max(size, int(tok.split('x')[0]))
        self.found.append((1000 + size if any(r.startswith('apple-touch') for r in rel) else size, href))


def page_icons(html, base):
    """Icônes déclarées dans la page, les plus grandes d'abord (apple-touch-icon prioritaire), en URL absolues."""
    p = _Icons()
    try: p.feed(html)
    except Exception: pass
    return [urllib.parse.urljoin(base, h) for _, h in sorted(p.found, key=lambda x: -x[0])[:3]]


def normalize(raw):
    """Octets d'une image → (WebP ≤ 20 Ko, côté le plus court) ; (None, côté) si trop petite ; (None, 0) si illisible."""
    try:
        im = Image.open(io.BytesIO(raw)); im.load()
    except Exception: return None, 0
    im = im.convert('RGBA'); side = min(im.size)
    if side < MIN_SIDE: return None, side
    box = im.getchannel('A').getbbox()
    if box and box != (0, 0) + im.size and (box[2] - box[0]) * (box[3] - box[1]) > 0.25 * im.size[0] * im.size[1]: im = im.crop(box)   # retire les marges transparentes
    im.thumbnail((128, 128), Image.LANCZOS)
    for q in (88, 75, 60, 45):
        buf = io.BytesIO(); im.save(buf, 'WEBP', quality=q, method=6)
        if buf.tell() <= MAX_BYTES: return buf.getvalue(), side
    return None, side


def _fetch(url, timeout=12):
    try: return get(url, timeout=timeout, retries=1, raw=True)
    except Exception: return None


def _globe():
    if not _GLOBE:
        b = _fetch('https://www.google.com/s2/favicons?domain=zz-aucun-site-9x.invalid&sz=128')
        _GLOBE.append(hashlib.md5(b).hexdigest() if b else '')
    return _GLOBE[0]


def find(sym, domain=None, src=None):
    """→ (octets WebP, source) ou (None, raison). `src` : URL d'image fournie (cryptos) ; `domain` : site de l'entreprise."""
    if src:
        raw = _fetch(src)
        webp, side = normalize(raw) if raw else (None, 0)
        return (webp, 'image fournie') if webp else (None, f'image fournie inutilisable ({side} px)')
    if not domain: return None, 'domaine inconnu'
    best, cands = (None, 0, ''), []
    html = _fetch(f'https://{domain}/') or _fetch(f'https://www.{domain}/')
    if html: cands += [(u, 'site') for u in page_icons(html.decode('utf-8', 'replace'), f'https://{domain}/')]
    cands += [(f'https://{domain}/apple-touch-icon.png', 'site'), (f'https://{domain}/favicon.ico', 'site')]
    for url, label in cands + [(f'https://www.google.com/s2/favicons?domain={domain}&sz=128', 'google')]:
        raw = _fetch(url)
        if not raw: continue
        if label == 'google' and hashlib.md5(raw).hexdigest() == _globe(): continue
        webp, side = normalize(raw)
        if webp and side > best[1]: best = (webp, side, label)
        if best[0] and best[1] >= GOOD_SIDE: break
    return (best[0], best[2]) if best[0] else (None, 'aucune icône exploitable')
