"""
gen_quiz_data.py — converts freecram_sc200.json → quiz_data.js
Uses local images from freecram_images/ (downloaded by the scraper).
"""
import json, sys, os

SRC     = "freecram_sc200.json"
DEST    = "quiz_data.js"
IMG_DIR = "freecram_images"

if not os.path.exists(SRC):
    print(f"ERROR: {SRC} not found — run the scraper first.")
    sys.exit(1)

with open(SRC, "r", encoding="utf-8") as f:
    data = json.load(f)

def local_path(qnum, url, global_idx):
    """Return relative local path if file exists, else None."""
    fname = url.rstrip("/").split("/")[-1]
    p = os.path.join(IMG_DIR, f"q{qnum:04d}_img{global_idx+1:02d}_{fname}")
    return p.replace("\\", "/") if os.path.exists(p) else None

def enc(url):
    """Encode spaces in URL for fallback."""
    return url.replace(" ", "%20")

found = 0
for q in data:
    qnum     = q.get("question_number", 0)
    all_urls = q.get("all_image_urls", [])

    # Build map: url → local path (using global index across all_image_urls)
    url_to_local = {}
    for i, url in enumerate(all_urls):
        lp = local_path(qnum, url, i)
        if lp:
            url_to_local[url] = lp
            found += 1

    q["question_images"] = [
        url_to_local.get(u) or enc(u)          # local if exists, else encoded remote
        for u in q.get("question_image_urls", [])
    ]
    q["explanation_images"] = [
        url_to_local.get(u) or enc(u)
        for u in q.get("explanation_image_urls", [])
    ]

with open(DEST, "w", encoding="utf-8") as f:
    f.write(f"// SC-200 Quiz Data — {len(data)} questions | {found} local images\n")
    f.write("const QUIZ_DATA = ")
    f.write(json.dumps(data, ensure_ascii=False))
    f.write(";\n")

print(f"[OK] {DEST}: {len(data)} questions, {found}/{found+0} images resolved locally")
