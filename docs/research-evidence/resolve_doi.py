# -*- coding: utf-8 -*-
"""按题名在 Crossref 反查 DOI（避免猜 DOI）。带 429 退避重试。"""
import json, time, urllib.request, urllib.parse, os

QUERIES = {
 "1.4a": "Constrained-CNN losses for weakly supervised segmentation Kervadec",
 "1.4b": "Uncertainty-aware multi-view co-training for semi-supervised medical image segmentation and domain adaptation",
 "1.6a": "Confidence Calibration and Predictive Uncertainty Estimation for Deep Medical Image Segmentation",
 "1.6b": "Exploring Uncertainty Measures in Deep Networks for Multiple Sclerosis Lesion Detection and Segmentation",
 "1.7a": "clDice a Novel Topology-Preserving Loss Function for Tubular Structure Segmentation",
 "1.8a": "nnDetection A Self-configuring Method for Medical Object Detection",
 "2.1a": "Validation comparison and combination of algorithms for automatic detection of pulmonary nodules in computed tomography images the LUNA16 challenge",
 "2.6a": "A systematic study of the class imbalance problem in convolutional neural networks Buda",
 "2.6b": "Focal Loss for Dense Object Detection Lin",
 "3.3a": "Adjusting batch effects in microarray expression data using empirical Bayes methods Johnson",
 "3.8b": "Deep learning with multimodal representation for pancancer prognosis prediction",
 "4.4a": "The R Package JMbayes for Fitting Joint Models for Longitudinal and Time-to-Event Data Using MCMC",
 "4.4b": "Time-dependent covariates in the Cox proportional-hazards regression model Fisher Lin",
 "4.8b": "Reporting and Interpreting Decision Curve Analysis A Guide for Investigators",
 "5.5a": "Federated learning in medicine facilitating multi-institutional collaborations without sharing patient data",
 "5.7a": "Underdiagnosis bias of artificial intelligence algorithms applied to chest radiographs in under-served patient populations",
 "2.5a2": "Assessment of Automated Disease Detection in Chest Radiographs patient level",
}

UA = {"User-Agent": "research-bot/1.0 (mailto:research@example.org)"}

def get(url, timeout=45, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 503):
                time.sleep(3 * (i + 1)); continue
            raise
        except Exception as e:
            last = e; time.sleep(2 * (i + 1))
    raise last

res = {}
for k, q in QUERIES.items():
    u = ("https://api.crossref.org/works?rows=3&select=DOI,title,issued,container-title,volume,page&query.bibliographic="
         + urllib.parse.quote(q))
    try:
        items = get(u)["message"]["items"]
        res[k] = [{"doi": it["DOI"], "title": (it.get("title") or [""])[0],
                   "year": (it.get("issued", {}).get("date-parts") or [[None]])[0][0],
                   "container": (it.get("container-title") or [""])[0],
                   "vol": it.get("volume"), "page": it.get("page")} for it in items]
        top = res[k][0]
        print(f"{k:6s} -> {top['doi']:38s} {top['year']} | {top['title'][:66]}")
    except Exception as e:
        print(f"{k:6s} !! {type(e).__name__}: {e}")
        res[k] = []
    time.sleep(1.2)

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "doi_resolve.json")
json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", p)
