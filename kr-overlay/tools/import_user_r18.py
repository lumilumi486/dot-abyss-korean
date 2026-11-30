"""Import the user's adult-story package (성인스토리_/캐릭터/*.json) into kr-overlay/user_r18.

Each part file becomes user_r18/novels/<file>.json ({ja: ko}); scene titles / synopses go to
user_r18/meta.json (titles / descriptions). term_replace in meta.json is kept. Lines with an empty
ko, or ko identical to ja (symbol-only lines), are skipped (upstream stays for them). Nothing is translated here.

usage: python3 -I import_user_r18.py <package dir containing 캐릭터/> [--replace]
  --replace  drop every existing user_r18 novel file first (the package is the whole set)
"""
import json, sys
from pathlib import Path

pkg = Path(sys.argv[1])
U = Path(__file__).resolve().parent.parent / "user_r18"
files, titles, descs = {}, {}, {}
for f in sorted((pkg / "캐릭터").glob("*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    for s in d["scenes"]:
        if s.get("title_ko"):
            titles[s["title_ja"]] = s["title_ko"]
        if s.get("synopsis_ko"):
            descs[s["synopsis_ja"]] = s["synopsis_ko"]
        for p in s["parts"]:
            m = files.setdefault(p["file"], {})
            for l in p["lines"]:
                if l.get("ko") and l["ko"] != l["ja"]:   # symbol-only lines (……♡) are the same in both
                    m[l["ja"]] = l["ko"]
nd = U / "novels"
if "--replace" in sys.argv:
    for f in nd.glob("*.json"):
        f.unlink()
for fid, m in files.items():
    (nd / f"{fid}.json").write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
mp = U / "meta.json"
meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
meta.setdefault("titles", {}).update(titles)
meta.setdefault("descriptions", {}).update(descs)
mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("files", len(files), "lines", sum(map(len, files.values())), "titles", len(titles), "descriptions", len(descs))
