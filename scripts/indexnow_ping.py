#!/usr/bin/env python3
"""Tell search engines that use IndexNow (Bing, Yandex, Seznam, Naver) which pages changed.

Run after a deploy. Reads public/sitemap.xml and submits the URLs whose lastmod is within the
last --days days (default 2), or every URL with --all (use that once after the first launch).
Does nothing when indexnow_key in site_config.json is empty.

Usage: python3 scripts/indexnow_ping.py [--all] [--days 2]
"""
import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_public_site import load_config  # noqa: E402
from qcommon import ROOT  # noqa: E402

ENDPOINT = "https://api.indexnow.org/indexnow"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--days", type=int, default=2)
    args = ap.parse_args()
    cfg = load_config()
    key = cfg.get("indexnow_key", "")
    if not key:
        print("indexnow_key is empty in site_config.json; nothing to do")
        return
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.parse(os.path.join(ROOT, "public", "sitemap.xml")).getroot()
    since = (datetime.date.today() - datetime.timedelta(days=args.days)).isoformat()
    urls = [u.find("s:loc", ns).text for u in root.findall("s:url", ns)
            if args.all or (u.find("s:lastmod", ns).text or "") >= since]
    if not urls:
        print("no pages changed recently; nothing submitted")
        return
    host = cfg["site_url"].split("://", 1)[1].split("/", 1)[0]
    for i in range(0, len(urls), 10000):  # IndexNow accepts up to 10,000 URLs per request
        body = json.dumps({"host": host, "key": key, "keyLocation": f"{cfg['site_url']}/{key}.txt",
                           "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print(f"submitted {len(urls[i:i + 10000])} URLs: HTTP {r.status}")
        except urllib.error.HTTPError as e:
            # 422 means the key file was not found at keyLocation yet; the deploy may still be propagating
            print(f"IndexNow answered HTTP {e.code}: {e.read()[:200]!r}")
        except urllib.error.URLError as e:
            print(f"could not reach IndexNow: {e.reason}")


if __name__ == "__main__":
    main()
