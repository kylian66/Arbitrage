import json, time, urllib.request, urllib.error
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36'
class Blocked(Exception): pass
def get(url, headers=None, timeout=20, retries=3, raw=False):
    h = {'User-Agent': UA, 'Accept': '*/*'}; h.update(headers or {})
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                b = r.read(); return b if raw else b.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                if i == retries - 1: raise Blocked(url)
                time.sleep(2 ** (i + 1)); continue
            if e.code in (404, 400): raise
            if i == retries - 1: raise
            time.sleep(1 + i)
        except (urllib.error.URLError, TimeoutError):
            if i == retries - 1: raise
            time.sleep(1 + i)
def get_json(url, **kw): return json.loads(get(url, **kw))
