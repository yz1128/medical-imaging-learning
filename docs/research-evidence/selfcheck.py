# -*- coding: utf-8 -*-
"""交付自查：22 子方向覆盖 / 来源栏非空 / 未找到条数 / 与前置笔记 DOI 重叠 / 未触碰文件。"""
import re, os, sys, hashlib, subprocess, json

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DOC = os.path.join(ROOT, "docs", "research-子方向事实要点-2026-11-13.md")
PREV = os.path.join(ROOT, "docs", "research-五方向事实要点-2026-11-13.md")

TARGETS = ["1.4", "1.6", "1.7", "1.8",
           "2.1", "2.4", "2.5", "2.6", "2.8",
           "3.3", "3.5", "3.6", "3.7", "3.8",
           "4.4", "4.8", "4.9",
           "5.4", "5.5", "5.7", "5.8", "5.9"]
SRC_RE = re.compile(r"10\.\d{4,9}/|https?://|path:\d+")

text = open(DOC, encoding="utf-8").read()
lines = text.splitlines()

# ---- 1) 解析「子方向」表：5 列表头 子方向|结论|来源|置信度|时效 ----
rows, cur_sec = [], None
for ln in lines:
    if ln.startswith("## "):
        m = re.match(r"## (\d)\.", ln)
        cur_sec = m.group(1) if m else None
    if not ln.startswith("|"):
        continue
    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
    if len(cells) != 5:
        continue
    if cells[0] in ("子方向",) or set(cells[0]) <= set("-: "):
        continue
    if not re.match(r"^\d\.\d\b", cells[0]):
        continue
    rows.append({"sec": cur_sec, "sub": cells[0].split()[0], "concl": cells[1],
                 "src": cells[2], "conf": cells[3], "note": cells[4]})

print("=" * 74)
print("[1] 子方向覆盖")
found = {}
for r in rows:
    found.setdefault(r["sub"], 0)
    found[r["sub"]] += 1
missing = [t for t in TARGETS if t not in found]
extra = [k for k in found if k not in TARGETS]
print(f"  数据行总数 = {len(rows)}")
print(f"  覆盖子方向 = {len(found)}/22")
print(f"  缺失 = {missing or '无'}")
print(f"  多余 = {extra or '无'}")
per = {k: v for k, v in sorted(found.items())}
print(f"  每项行数 = {per}")

# ---- 2) 来源栏非空 ----
bad = [r for r in rows if not SRC_RE.search(r["src"])]
print("\n[2] 无来源断言")
print(f"  来源栏未匹配 `10\\.\\d{{4,9}}/|https?://|path:\\d+` 的行数 = {len(bad)}")
for r in bad:
    print("   !", r["sub"], "|", r["concl"][:40], "| src=", r["src"][:60])

# ---- 3) 置信度取值合法 ----
badconf = [r for r in rows if not re.match(r"^[ABC]", r["conf"])]
print(f"\n[3] 置信度列非法值 = {len(badconf)}")

# ---- 4) 「未找到」条数 ----
print("\n[4] 「未找到」清单")
sec_counts, cur, in_nf = {}, None, False
for ln in lines:
    if ln.startswith("## "):
        m = re.match(r"## (\d)\.", ln)
        cur = m.group(1) if m else None
        in_nf = False
    if ln.strip() == "### 未找到":
        in_nf = True; sec_counts.setdefault(cur, []); continue
    if in_nf:
        if ln.startswith("#"):
            in_nf = False; continue
        m = re.match(r"^(\d+)\.\s", ln)
        if m:
            sec_counts[cur].append(int(m.group(1)))
total_nf = 0
for k in sorted(sec_counts):
    idx = sec_counts[k]
    oknum = idx == list(range(1, len(idx) + 1))
    total_nf += len(idx)
    print(f"  0{k} 分割/分类等第{k}节: {len(idx)} 条, 编号连续={oknum}")
print(f"  合计 = {total_nf} 条（正文 §6.4 声明 18 条）")

# ---- 5) 与前置笔记的 DOI 重叠（防复述） ----
prev_dois = set(re.findall(r"10\.\d{4,9}/[^\s`（）()，。；、\"'|]+", open(PREV, encoding="utf-8").read()))
prev_dois = {d.rstrip(".,;") for d in prev_dois}
cur_dois = {d.rstrip(".,;") for d in re.findall(r"10\.\d{4,9}/[^\s`（）()，。；、\"'|]+", text)}
overlap = sorted(cur_dois & prev_dois)
print(f"\n[5] 与前置笔记 DOI 重叠")
print(f"  前置笔记 DOI 数 = {len(prev_dois)}；本笔记 DOI 数 = {len(cur_dois)}")
print(f"  重叠 = {len(overlap)} 个: {overlap if overlap else '无'}")

# ---- 6) 未触碰文件 ----
print("\n[6] 未触碰文件核对")
def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()
for f in ["docs/research-五方向事实要点-2026-11-13.md", "glossary-graph.json", "build_navigation.py",
          "direction-segmentation.html", "direction-classification.html", "direction-radiomics.html",
          "direction-prognosis.html", "direction-domain-generalization.html"]:
    p = os.path.join(ROOT, f)
    print(f"  {md5(p)}  {f}")
try:
    out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    changed = [l for l in out.splitlines() if l.strip()]
    print("  git status --porcelain:")
    for l in changed:
        print("   ", l)
except Exception as e:
    print("  git status 失败:", e)
print("=" * 74)
