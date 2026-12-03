#!/usr/bin/env python3
"""Quarterly Google Scholar check for www.majidhajibagheri.com.

Fetches the public Scholar profile, compares it with tools/scholar-baseline.json
(the list as of the last check) and with the titles shown on the website, and
prints what is new, what changed, and which Scholar entries the site lacks.

  python3 tools/scholar_check.py            # report only
  python3 tools/scholar_check.py --update   # also save the current list as the new baseline
"""
import html, json, re, sys, unicodedata, urllib.request
from pathlib import Path

USER = "2ZuanigAAAAJ"
ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "tools" / "scholar-baseline.json"
# Entries Majid chose to keep as they are on the website (Dec 3, 2026): not reported as "missing".
#   r0BpntZqJG4C  WNC 2024 Best Poster: shown under Awards, not in the conference list.
# Also kept as is (no action needed): CSSTC year shown as 2024 on the site; IFETC author order as on the site.
IGNORE_MISSING = {"2ZuanigAAAAJ:r0BpntZqJG4C"}
URL = f"https://scholar.google.com/citations?user={USER}&hl=en&cstart=0&pagesize=100&sortby=pubdate"


def norm(t):
    t = unicodedata.normalize("NFKD", html.unescape(t)).lower()
    t = re.sub(r"[‐-―]", "-", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"})
    s = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "ignore")
    if "unusual traffic" in s.lower() or "captcha" in s.lower():
        sys.exit("BLOCKED: Google Scholar asked for a CAPTCHA; try again later.")
    rows = re.findall(r'href="([^"]*citation_for_view=[^"]*)" class="gsc_a_at">(.*?)</a>.*?<div class="gs_gray">(.*?)</div><div class="gs_gray">(.*?)</div>.*?class="gsc_a_h gsc_a_hc gs_ibl">(\d*)</span>', s, re.S)
    out = []
    for href, t, a, v, y in rows:
        clean = lambda x: html.unescape(re.sub("<.*?>", "", x)).strip()
        out.append({"title": clean(t), "authors": clean(a), "venue": clean(v), "year": y,
                    "id": re.search(r"citation_for_view=([^&\"]+)", html.unescape(href)).group(1),
                    "url": "https://scholar.google.com" + html.unescape(href)})
    if not out:
        sys.exit("ERROR: no entries parsed; the Scholar page layout may have changed.")
    return out


def site_titles():
    s = (ROOT / "index.html").read_text(encoding="utf-8")
    s = s[s.rindex("window.SITE = {"):]
    return {norm(m) for m in re.findall(r"title: '((?:[^'\\]|\\.)*)'", s)}


def main():
    cur = fetch()
    base = json.loads(BASE.read_text()) if BASE.exists() else []
    bid = {e["id"]: e for e in base}
    site = site_titles()
    new = [e for e in cur if e["id"] not in bid]
    changed = [(bid[e["id"]], e) for e in cur if e["id"] in bid and (bid[e["id"]]["venue"], bid[e["id"]]["year"], bid[e["id"]]["title"]) != (e["venue"], e["year"], e["title"])]
    removed = [e for e in base if e["id"] not in {c["id"] for c in cur}]
    def same(a, b):  # tolerant title match: shared-word overlap, ignoring short words
        wa = {w for w in a.split() if len(w) > 3}; wb = {w for w in b.split() if len(w) > 3}
        return bool(wa) and len(wa & wb) / len(wa | wb) >= 0.6
    missing = [e for e in cur if e["id"] not in IGNORE_MISSING and not any(same(norm(e["title"]), t) for t in site)]
    print(f"Scholar entries: {len(cur)} (baseline {len(base)})")
    for label, items in [("NEW since last check", new), ("REMOVED from Scholar", removed)]:
        print(f"\n## {label}: {len(items)}")
        for e in items: print(f"- [{e['year']}] {e['title']} | {e['venue']} | {e['authors']}\n  {e['url']}")
    print(f"\n## CHANGED (venue/year/title): {len(changed)}")
    for o, e in changed: print(f"- {e['title']}\n  was: {o['venue']} ({o['year']})\n  now: {e['venue']} ({e['year']})\n  {e['url']}")
    print(f"\n## On Scholar but not found on the website: {len(missing)}")
    for e in missing: print(f"- [{e['year']}] {e['title']} | {e['venue']}\n  {e['url']}")
    if "--update" in sys.argv:
        BASE.write_text(json.dumps(cur, indent=1, ensure_ascii=False) + "\n")
        print(f"\nBaseline updated: {BASE}")


if __name__ == "__main__":
    main()
