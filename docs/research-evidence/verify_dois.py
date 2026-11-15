# -*- coding: utf-8 -*-
"""最终 DOI 校验 + 元数据（题名/年份/期刊/卷/页）。输出 doi_check.json"""
import json, os, time, urllib.request, urllib.parse

DOIS = [
 # 01
 "10.1016/j.media.2019.02.009", "10.1016/j.media.2020.101766",
 "10.1109/TMI.2020.3006437", "10.1016/j.media.2019.101557",
 "10.1109/CVPR46437.2021.01629", "10.1007/BFb0056195", "10.1109/ICCV.2017.322",
 # 02
 "10.1016/j.media.2017.06.015", "10.1038/s41591-019-0508-1",
 "10.1038/s41597-019-0322-0", "10.1148/radiol.2019191293",
 "10.1016/j.neunet.2018.07.011", "10.1038/s41591-020-0942-0", "10.1136/bmj.m689",
 # 03
 "10.1093/biostatistics/kxj037", "10.1038/s41598-020-66110-w",
 "10.1002/jmri.25279", "10.1158/1078-0432.CCR-14-0990",
 "10.1038/s41467-020-15027-z", "10.1038/s41598-017-00665-z",
 "10.1158/1078-0432.CCR-17-0853", "10.1093/bioinformatics/btz342",
 # 04
 "10.1146/annurev.publhealth.20.1.145", "10.18637/jss.v072.i07",
 "10.1177/0272989X06295361", "10.1016/j.eururo.2018.08.038",
 # 05
 "10.1016/j.media.2020.101907", "10.1038/s41598-020-69250-1",
 "10.1038/s41591-021-01506-3", "10.1038/s41591-021-01595-0",
 "10.1073/pnas.1919012117", "10.1371/journal.pmed.1002683",
 "10.1016/j.media.2023.102918",
 # 标准（正文引用）
 "10.1136/bmj-2023-078378",
]
UA = {"User-Agent": "research-bot/1.0 (mailto:research@example.org)"}
HERE = os.path.dirname(os.path.abspath(__file__))

def get(url, t=50, tries=6):
    last = None
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t))
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise last

out, ok = [], 0
for doi in DOIS:
    rec = {"doi": doi}
    try:
        m = get("https://api.crossref.org/works/" + urllib.parse.quote(doi))["message"]
        rec.update(ok=True,
                   title=(m.get("title") or [""])[0],
                   journal=(m.get("container-title") or [""])[0],
                   year=(m.get("issued", {}).get("date-parts") or [[None]])[0][0],
                   volume=m.get("volume"), issue=m.get("issue"), page=m.get("page"))
        ok += 1
    except Exception as e:
        rec.update(ok=False, err=f"{type(e).__name__}: {e}")
    out.append(rec)
    print(f"{'OK ' if rec['ok'] else 'FAIL'} {doi:34s} {rec.get('year')} {rec.get('journal','')[:34]:34s} v{rec.get('volume')} p{rec.get('page')}")
    time.sleep(1.5)

json.dump(out, open(os.path.join(HERE, "doi_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\nCrossref resolve: {ok}/{len(DOIS)}")
