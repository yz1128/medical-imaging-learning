# -*- coding: utf-8 -*-
"""批量核 DOI：Crossref 题名/年份/期刊 + Europe PMC 摘要（含 PMCID/OA 标记）。
输出 docs/research-evidence/meta.json
"""
import json, time, urllib.request, urllib.parse, os, sys

DOIS = {
 # 01 分割
 "1.4a": "10.1016/j.media.2018.12.003",          # Kervadec constrained-CNN weakly sup
 "1.4b": "10.1016/j.media.2020.101766",          # Xia UAMT semi-supervised
 "1.6a": "10.1109/TMI.2019.2950300",             # Mehrtash calibration/uncertainty review
 "1.6b": "10.1016/j.media.2020.101775",          # Nair uncertainty MS lesion
 "1.7a": "10.1109/CVPR46437.2021.01635",         # clDice
 "1.7b": "10.1007/BFb0056195",                   # Frangi vesselness
 "1.8a": "10.1007/978-3-030-87240-3_52",         # nnDetection
 "1.8b": "10.1109/ICCV.2017.322",                # Mask R-CNN
 # 02 分类
 "2.1a": "10.1016/j.media.2017.06.015",          # LUNA16
 "2.4a": "10.1038/s41591-019-0508-1",            # Campanella MIL pathology
 "2.4b": "10.48550/arXiv.1802.04712",            # ABMIL (arXiv DOI, 可能不存在)
 "2.5a": "10.1148/radiol.2019191293",            # Majkowska population-adjusted
 "2.5b": "10.1038/s41597-019-0322-0",            # MIMIC-CXR-JPG patient-level split
 "2.6a": "10.1016/j.neunet.2018.10.002",         # Buda imbalance study
 "2.6b": "10.1109/ICCV.2017.324",                # Focal loss
 "2.8a": "10.1038/s41591-020-0942-0",            # Tschandl human-computer collaboration
 "2.8b": "10.1136/bmj.m689",                     # Nagendran AI vs clinicians
 # 03 组学
 "3.3a": "10.1093/biostatistics/kxj037",         # ComBat Johnson 2007
 "3.3b": "10.1038/s41598-020-66110-w",           # Da-ano ComBat radiomics
 "3.5a": "10.1002/jmri.25279",                   # Wu habitat DCE-MRI
 "3.5b": "10.1158/1078-0432.CCR-14-0990",        # O'Connor intratumor heterogeneity
 "3.6a": "10.1080/23808993.2019.1585805",        # Parekh & Jacobs deep radiomics
 "3.6b": "10.1038/s41571-021-00560-7",           # Bera radiomics AI review
 "3.7a": "10.1038/s41598-017-00665-z",           # Fave delta-radiomics
 "3.8a": "10.1158/1078-0432.CCR-17-0853",        # Chaudhary multi-omics HCC
 "3.8b": "10.1093/bioinformatics/btz342",        # Cheerla & Gevaert pancancer
 # 04 预后
 "4.4a": "10.18637/jss.v072.i07",                # JMbayes
 "4.4b": "10.1146/annurev.publhealth.20.1.145",  # Fisher & Lin time-dependent covariate
 "4.8a": "10.1177/0272989X06295361",             # Vickers & Elkin DCA
 "4.8b": "10.1016/j.eururo.2018.08.038",         # Van Calster DCA reporting
 # 05 域泛化
 "5.4a": "10.1016/j.media.2020.101907",          # Karani TTA medical seg
 "5.4b": "10.48550/arXiv.2006.10726",            # Tent
 "5.5a": "10.1038/s41598-020-69250-1",           # Sheller federated
 "5.5b": "10.1038/s41591-021-01506-3",           # Dayan federated COVID
 "5.7a": "10.1038/s41591-021-01595-0",           # Seyyed-Kalantari underdiagnosis bias
 "5.7b": "10.1073/pnas.1919012117",              # Larrazabal gender imbalance
 "5.8a": "10.1371/journal.pmed.1002683",         # Zech generalization
 "5.9a": "10.1016/j.media.2023.102918",          # Mazurowski SAM medical
}

UA = {"User-Agent": "research-bot/1.0 (mailto:research@example.org)"}

def get(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=timeout))

out = {}
for k, doi in DOIS.items():
    rec = {"doi": doi}
    # Crossref
    try:
        m = get("https://api.crossref.org/works/" + urllib.parse.quote(doi))["message"]
        rec["cr_ok"] = True
        rec["title"] = (m.get("title") or [""])[0]
        rec["container"] = (m.get("container-title") or [""])[0]
        rec["year"] = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
        rec["volume"] = m.get("volume"); rec["page"] = m.get("page")
    except Exception as e:
        rec["cr_ok"] = False; rec["cr_err"] = f"{type(e).__name__}: {e}"
    # Europe PMC
    try:
        q = urllib.parse.quote(f'DOI:"{doi}"')
        d = get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=core&pageSize=5")
        rec["epmc_hits"] = d.get("hitCount", 0)
        if d.get("hitCount"):
            r = d["resultList"]["result"][0]
            rec["pmid"] = r.get("pmid"); rec["pmcid"] = r.get("pmcid")
            rec["isOA"] = r.get("isOpenAccess"); rec["hasTextMinedTerms"] = r.get("hasTextMinedTerms")
            rec["epmc_title"] = r.get("title")
            rec["abstract"] = r.get("abstractText", "")
    except Exception as e:
        rec["epmc_err"] = f"{type(e).__name__}: {e}"
    out[k] = rec
    print(f"{k:6s} CR={'OK' if rec.get('cr_ok') else 'FAIL'} "
          f"{rec.get('year')} pmcid={rec.get('pmcid')} OA={rec.get('isOA')} "
          f"| {(rec.get('title') or rec.get('cr_err') or '')[:70]}")
    time.sleep(0.35)

dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meta.json")
with open(dst, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\nwritten", dst, len(out), "records")
print("CR ok:", sum(1 for v in out.values() if v.get("cr_ok")), "/", len(out))
