"""Yahoo Finance via la bibliothèque yfinance (non officielle, usage privé). Cotations + historiques en requêtes groupées.
Interface du provider : quotes(tickers) → {ticker: quote} ; hists(tickers, per) → {ticker: (t[], v[])}.
Pour changer de source plus tard : écrire un module avec la même interface et mettre à jour market_symbols.provider."""
import os, time
import yfinance as yf
from .http import Blocked

PER = {'1J': ('1d', '5m'), '1S': ('5d', '30m'), '1M': ('1mo', '1d'), '3M': ('3mo', '1d'),
       '1A': ('1y', '1d'), '5A': ('5y', '1wk')}
FRESH = 45 * 60          # dernière barre < 45 min (retard de 15 min inclus) → marché considéré ouvert


def _download(tickers, period, interval, threads):
    try:
        from yfinance import shared
        shared._ERRORS.clear()
    except Exception:
        shared = None
    df = yf.download(tickers, period=period, interval=interval, group_by='ticker', threads=threads,
                     progress=False, auto_adjust=False)
    errs = getattr(shared, '_ERRORS', {}) if shared else {}
    limited = [t for t, e in errs.items() if 'Too Many Requests' in str(e) or '429' in str(e) or 'RateLimit' in str(e)]
    if limited and (df is None or df.empty or len(limited) >= max(3, len(tickers) // 2)):
        raise Blocked(f'Yahoo limite le débit (429) sur {len(limited)} ticker(s) — abandon de la passe')
    return df, errs


def _frame(df, t, many):
    sub = df[t] if many or df.columns.nlevels > 1 else df      # yfinance renvoie des colonnes (ticker, champ) même pour un seul ticker
    return sub.dropna(subset=['Close'])


THREADS = os.environ.get('YF_THREADS', '1') != '0'     # YF_THREADS=0 → requêtes séquentielles (plus lent, plus doux)


DAILY_ONLY = {'^SKEW'}   # indices publiés en clôture quotidienne seulement (pas de barres intraday)


def _daily_quotes(tickers, on_error=None):
    out = {}
    if not tickers: return out
    df, errs = _download(tickers, '1mo', '1d', THREADS); many = len(tickers) > 1
    for t in tickers:
        try:
            s = _frame(df, t, many)
            if s.empty: raise ValueError(str(errs.get(t, 'aucune donnée'))[:60])
            last = s.iloc[-1]
            out[t] = dict(last=float(last['Close']), open=float(last['Open']), hi=float(last['High']), lo=float(last['Low']),
                          prev_close=float(s['Close'].iloc[-2]) if len(s) > 1 else None, currency=None, state='CLOSED', src_ts=int(s.index[-1].timestamp()))
        except Exception as e:
            if on_error: on_error(t, e)
    return out


def describe(ticker):
    """Nom d'un ticker ajouté par un utilisateur ; None si Yahoo ne renvoie aucune cotation récente."""
    tk = yf.Ticker(ticker)
    h = tk.history(period='1mo', interval='1d')
    if h is None or h.empty: return None
    m = tk.history_metadata or {}
    return (m.get('longName') or m.get('shortName') or ticker)[:80]


def website(ticker):
    """Site officiel d'un ticker (fiche Yahoo) ; None si absent ou si Yahoo refuse."""
    try: return (yf.Ticker(ticker).info or {}).get('website')
    except Exception: return None


def quotes(tickers, workers=None, delay=None, on_error=None, threads=None):
    """Barres 5 min des 5 derniers jours → dernier prix, ouverture / haut / bas du jour, clôture veille, état."""
    tickers = list(dict.fromkeys(tickers))
    out = _daily_quotes([t for t in tickers if t in DAILY_ONLY], on_error)
    tickers = [t for t in tickers if t not in DAILY_ONLY]
    if not tickers: return out
    df, errs = _download(tickers, '5d', '5m', THREADS if threads is None else threads)
    many = len(tickers) > 1; now = time.time()
    for t in tickers:
        try:
            s = _frame(df, t, many)
            if s.empty: raise ValueError(str(errs.get(t, 'aucune donnée'))[:60])
            day = s.index.date; today = s[day == day[-1]]; before = s[day != day[-1]]
            last_ts = int(s.index[-1].timestamp())
            out[t] = dict(last=float(today['Close'].iloc[-1]), open=float(today['Open'].iloc[0]),
                          hi=float(today['High'].max()), lo=float(today['Low'].min()),
                          prev_close=float(before['Close'].iloc[-1]) if len(before) else None,
                          currency=None, state='REGULAR' if now - last_ts < FRESH else 'CLOSED', src_ts=last_ts)
        except Exception as e:
            if on_error: on_error(t, e)
    return out


def hists(tickers, per, threads=None, on_error=None):
    rng, itv = PER[per]
    if per == '1J': rng = '5d'          # fenêtre de 5 jours, on ne garde que la dernière séance (week-ends, jours fériés)
    tickers = list(dict.fromkeys(tickers)); out = {}
    if per in ('1J', '1S'): tickers = [t for t in tickers if t not in DAILY_ONLY]
    if not tickers: return out
    df, errs = _download(tickers, rng, itv, THREADS if threads is None else threads); many = len(tickers) > 1
    for t in tickers:
        try:
            s = _frame(df, t, many)
            if len(s) < 2: raise ValueError('historique vide')
            if per == '1J': s = s[s.index.date == s.index.date[-1]]
            out[t] = ([int(x.timestamp()) for x in s.index], [float(x) for x in s['Close']])
        except Exception as e:
            if on_error: on_error(t, e)
    return out


def fundamentals(tickers, delay=0.5, on_error=None):
    """Fondamentaux par action (une requête par ticker, espacées) → {ticker: {data, domain}}.
    Champs absents = clés omises (jamais de valeur inventée). mcap en milliards de la devise de cotation ;
    rendement = dividende annuel / cours ; prochains résultats = date future seulement."""
    import datetime as dt
    from urllib.parse import urlparse
    out, bad, now = {}, 0, time.time()
    for t in dict.fromkeys(tickers):
        try:
            info = yf.Ticker(t).info or {}
            bad = 0
        except Exception as e:
            bad += 1
            if on_error: on_error(t, e)
            if bad >= 5: raise Blocked('Yahoo refuse les requêtes de fondamentaux (5 échecs consécutifs) — abandon de la passe')
            time.sleep(delay); continue
        num = lambda k: info.get(k) if isinstance(info.get(k), (int, float)) and info.get(k) > 0 else None
        d = {}
        if num('marketCap'): d['mcap'] = round(num('marketCap') / 1e9, 2)
        if num('trailingPE'): d['pe'] = round(num('trailingPE'), 2)
        px = num('currentPrice') or num('regularMarketPrice')
        same = info.get('currency') and info.get('currency') == info.get('financialCurrency', info.get('currency'))   # dividende et cours dans la même devise, sinon rendement omis
        if num('dividendRate') and px and same: d['yield'] = round(num('dividendRate') / px * 100, 2)
        if num('fiftyTwoWeekHigh'): d['hi52'] = num('fiftyTwoWeekHigh')
        if num('fiftyTwoWeekLow'): d['lo52'] = num('fiftyTwoWeekLow')
        ts = info.get('earningsTimestamp') or info.get('earningsTimestampStart')
        if isinstance(ts, (int, float)) and ts > now: d['earnings'] = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
        if info.get('currency'): d['ccy'] = info['currency']
        site = urlparse(info.get('website') or '').netloc.lower().removeprefix('www.')
        if d: out[t] = dict(data=d, domain=site or None)
        elif on_error: on_error(t, ValueError('aucun champ'))
        time.sleep(delay)
    return out


def news(topics, per=10, delay=0.7, on_error=None):
    """Titres d'actualité par sujet via yfinance (Ticker.news) : titre, éditeur, date, lien — jamais le texte de l'article.
    topics : [(ticker Yahoo, symbole interne ou None, mots-clés)]. Yahoo renvoie aussi des articles « liés » qui parlent d'autres sociétés :
    un titre n'est rattaché à un instrument que s'il contient un de ses mots-clés, sinon sym = None (titre général)."""
    import datetime as dt, hashlib
    out, byid, bad = [], {}, 0
    for t, sym, kw in topics:
        try:
            items = yf.Ticker(t).news or []; bad = 0
        except Exception as e:
            bad += 1
            if on_error: on_error(t, e)
            if bad >= 4: raise Blocked('Yahoo refuse les requêtes d\'actualités (4 échecs consécutifs) — abandon de la passe')
            time.sleep(delay); continue
        for it in items[:per]:
            c = it.get('content', it) or {}
            title = (c.get('title') or '').strip()
            url = ((c.get('canonicalUrl') or c.get('clickThroughUrl') or {}).get('url') or '').strip()
            pub = c.get('pubDate') or c.get('displayTime')
            if not (title and url.startswith('http') and pub): continue        # pas de date fiable → écarté (jamais daté « maintenant »)
            try: ts = dt.datetime.fromisoformat(pub.replace('Z', '+00:00'))
            except ValueError: continue
            nid = hashlib.sha1(url.encode()).hexdigest()[:16]
            hit = sym if (sym and any(k in title.lower() for k in kw)) else None
            if nid in byid:
                if byid[nid]['sym'] is None and hit: byid[nid]['sym'] = hit
                continue
            byid[nid] = dict(id=nid, ts=ts.isoformat(), title=title[:300], url=url, src=((c.get('provider') or {}).get('displayName') or 'Yahoo Finance')[:40],
                             tag='Marchés', imp=1, sym=hit)
            out.append(byid[nid])
        time.sleep(delay)
    return out
