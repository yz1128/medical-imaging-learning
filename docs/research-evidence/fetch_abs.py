# -*- coding: utf-8 -*-
"""抓 Europe PMC 摘要 + 开放获取全文 XML 快照。输出 abstracts.json / quotes.txt"""
import json, time, os, re, urllib.request, urllib.parse

DOIS = {
 "1.4a": "10.1016/j.media.2019.02.009",
 "1.4b": "10.1016/j.media.2020.101766",
 "1.6a": "10.1109/TMI.2020.3006437",
 "1.6b": "10.1016/j.media.2019.101557",
 "1.7a": "10.1109/CVPR46437.2021.01629",
 "1.7b": "10.1007/BFb0056195",
 "1.8a": "10.1007/978-3-030-87240-3_51",
 "1.8b": "10.1109/ICCV.2017.322",
 "2.1a": "10.1016/j.media.2017.06.015",
 "2.4a": "10.1038/s41591-019-0508-1",
 "2.5a": "10.1148/radiol.2019191293",
 "2.5b": "10.1038/s41597-019-0322-0",
 "2.6a": "10.1016/j.neunet.2018.07.011",
 "2.6b": "10.1109/ICCV.2017.324",
 "2.8a": "10.1038/s41591-020-0942-0",
 "2.8b": "10.1136/bmj.m689",
 "3.3a": "10.1093/biostatistics/kxj037",
 "3.3b": "10.1038/s41598-020-66110-w",
 "3.5a": "10.1002/jmri.25279",
 "3.5b": "10.1158/1078-0432.CCR-14-0990",
 "3.6a": "10.1080/23808993.2019.1585805",
 "3.6b": "10.1038/s41571-021-00560-7",
 "3.7a": "10.1038/s41598-017-00665-z",
 "3.8a": "10.1158/1078-0432.CCR-17-0853",
 "3.8b": "10.1093/bioinformatics/btz342",
 "4.4a": "10.18637/jss.v072.i07",
 "4.4b": "10.1146/annurev.publhealth.20.1.145",
 "4.8a": "10.1177/0272989X06295361",
 "4.8b": "10.1016/j.eururo.2018.08.038",
 "5.4a": "10.1016/j.media.2020.101907",
 "5.5a": "10.1038/s41598-020-69250-1",
 "5.5b": "10.1038/s41591-021-01506-3",
 "5.7a": "10.1038/s41591-021-01595-0",
 "5.7b": "10.1073/pnas.1919012117",
 "5.8a": "10.1371/journal.pmed.1002683",
 "5.9a": "10.1016/j.media.2023.102918",
}
UA = {"User-Agent": "research-bot/1.0 (mailto:research@example.org)"}
HERE = os.path.dirname(os.path.abspath(__file__))

def get(url, timeout=60, tries=3, raw=False):
    last = None
    for i in range(tries):
        try:
            r = urllib.request.Request(url, headers=UA)
            b = urllib.request.urlopen(r, timeout=timeout).read()
            return b if raw else json.loads(b)
        except Exception as e:
            last = e; time.sleep(2 * (i + 1))
    raise last

recs = {}
for k, doi in DOIS.items():
    rec = {"doi": doi}
    try:
        q = urllib.parse.quote(f'DOI:"{doi}"')
        d = get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=core&pageSize=3")
        if d.get("hitCount"):
            r = d["resultList"]["result"][0]
            for f in ("id","pmid","pmcid","doi","title","authorString","journalTitle","pubYear",
                      "isOpenAccess","inEPMC","hasPDF","abstractText"):
                if r.get(f): rec[f] = r[f]
        else:
            rec["note"] = "europepmc hitCount=0"
    except Exception as e:
        rec["err"] = f"{type(e).__name__}: {e}"
    recs[k] = rec
    print(f"{k:5s} pmcid={rec.get('pmcid')} OA={rec.get('isOpenAccess')} abs={len(rec.get('abstractText','') or '')}c | {(rec.get('title') or rec.get('note') or rec.get('err') or '')[:62]}")
    time.sleep(0.6)

json.dump(recs, open(os.path.join(HERE, "abstracts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# 开放获取全文 XML 快照
for k, rec in recs.items():
    pmcid = rec.get("pmcid")
    if not pmcid or rec.get("isOpenAccess") != "Y":
        continue
    try:
        xml = get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML", raw=True)
        txt = xml.decode("utf-8", "ignore")
        open(os.path.join(HERE, f"{k}_{pmcid}.xml"), "w", encoding="utf-8").write(txt)
        print("  saved", pmcid, len(txt), "bytes")
    except Exception as e:
        print("  fulltext FAIL", pmcid, type(e).__name__)
    time.sleep(0.6)
print("done")
