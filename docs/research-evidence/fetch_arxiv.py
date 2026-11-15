# -*- coding: utf-8 -*-
"""抓 arXiv 摘要 + 官方文档/标准页面快照。"""
import json, os, re, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (research-bot; mailto:research@example.org)"}

ITEMS = {
 "1.7a_cldice":  "https://export.arxiv.org/api/query?id_list=2003.07311",
 "1.8a_nndet":   "https://export.arxiv.org/api/query?id_list=2106.00817",
 "2.4b_abmil":   "https://export.arxiv.org/api/query?id_list=1802.04712",
 "2.6b_focal":   "https://export.arxiv.org/api/query?id_list=1708.02002",
 "5.4b_tent":    "https://export.arxiv.org/api/query?id_list=2006.10726",
 "5.8b_wilds":   "https://export.arxiv.org/api/query?id_list=2010.05936",
 "5.8c_domainbed":"https://export.arxiv.org/api/query?id_list=2007.01434",
 "5.9b_universeg":"https://export.arxiv.org/api/query?id_list=2304.06131",
}

def get(url, timeout=60, raw=False):
    req = urllib.request.Request(url, headers=UA)
    b = urllib.request.urlopen(req, timeout=timeout).read()
    return b if raw else b.decode("utf-8", "ignore")

for k, u in ITEMS.items():
    try:
        t = get(u)
        open(os.path.join(HERE, k + ".xml"), "w", encoding="utf-8").write(t)
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        ab = re.search(r"<summary>(.*?)</summary>", t, re.S)
        tt = re.sub(r"\s+", " ", m.group(1)).strip() if m else "?"
        aa = re.sub(r"\s+", " ", ab.group(1)).strip() if ab else ""
        print("=" * 70)
        print(k, "|", tt[:95])
        print(aa[:1400])
    except Exception as e:
        print(k, "FAIL", type(e).__name__, e)
    time.sleep(3)
