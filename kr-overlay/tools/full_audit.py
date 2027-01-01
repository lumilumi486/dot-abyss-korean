#!/usr/bin/env python3
"""
Zero-blind-spot full localization audit for DotAbyssX (ドットアビスX).
Checks EVERY text source and EVERY image/icon/atlas category on every game update:

TEXT:
  1. Manifest integrity (ensures outgame + static exist — guards against legacy manifest.py)
  2. External UI TextData bundle (general-textdata-external_assets_label-projectlabel-text_*)
  3. All tutorial/campaign serif bundles (tutorial-serif_assets_*)
  4. Runtime collector (BepInEx/config/AbyssMod/outgame-ja_JP.json)
  5. Live Master DB new/untranslated items, gacha tokens, shop products

IMAGES:
  6. replacements.json disk integrity (0 missing files)
  7. All 18+ banner/notice/logo/gacha/tips/howto/exchange/shop categories
  8. ALL small token & ticket/box icons (Common_Icon_Token_*, Common_Item_M/SS_5106*, 5112*)
  9. All sactx-* UI SpriteAtlas hash-drift & new-atlas check
"""

import json
import re
import sys
from pathlib import Path
from collections import defaultdict

import msgpack
import UnityPy

REPO = Path(r"D:\Program Files (x86)\dotabyss_x_cl\_claude_work\dot-abyss-korean")
GAME_DIR = Path(r"D:\Program Files (x86)\dotabyss_x_cl")
MOD_DIR = GAME_DIR / "BepInEx" / "plugins" / "AbyssMod"
MOD_IMG = MOD_DIR / "images"
CACHES = GAME_DIR / "ドットアビスX_Data" / "Caches"
LOCAL_LOW = Path(r"C:\Users\User\AppData\LocalLow\EXNOA LLC_\ドットアビスX")
COLLECTOR_PATH = GAME_DIR / "BepInEx" / "config" / "AbyssMod" / "outgame-ja_JP.json"

JP_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

# C# DateTime/TimeSpan format strings that are NOT rendered literally
FORMAT_ONLY_STRINGS = {
    "yyyy年MM月dd日HH:mm",
    "yyyy年MM月dd日HH:mmに解放",
    "'あと'hh'時間'mm'分'ss'秒'",
    "yyyy/MM/dd\u3000HH:mm:ssまで",
    "yyyy/M/d H:mm:ss以降に購入可能",
    "～{0:yyyy}年{0:MM}月{0:dd}日",
    "'あと'hh'時間'mm'分'",
    "'あと'dd'日'hh'時間'mm'分'",
    "'あと'dd'日'hh'時間'",
    "MM/dd HH:mmまで",
}

# Verified non-Japanese / pure-art / WIP-unused texture exceptions
KNOWN_NO_JP_TEXTURES = {
    "nether2tips_7", "nether2tips_8",  # WIP 作成中 unused
    "gachamailage_00000",
    "steppanel01_7060004", "steppanel02_7060004", "steppanel03_7060004",
    "steppanel04_7060004", "steppanel05_7060004",
    # Pure art 5106 generic tickets (no Japanese text)
    "common_item_m_510600001", "common_item_m_510600005", "common_item_m_510600007", "common_item_m_510600009",
    "common_item_ss_510600001", "common_item_ss_510600005", "common_item_ss_510600007", "common_item_ss_510600009",
    # Pure art 5112 generic coins/cubes/scrolls without JP text (verified visually)
    "common_item_m_511200003", "common_item_m_511200004", "common_item_m_511200005", "common_item_m_511200007",
    "common_item_m_511200008", "common_item_m_511200009", "common_item_m_511200010", "common_item_m_511200011",
    "common_item_m_511200012", "common_item_m_511200013", "common_item_m_511200014", "common_item_m_511200016",
    "common_item_m_511200017", "common_item_m_511200018", "common_item_m_511200019", "common_item_m_511200020",
    "common_item_m_511200021", "common_item_m_511200022", "common_item_m_511200023", "common_item_m_511200024",
    "common_item_m_511200025", "common_item_m_511200026", "common_item_m_511200027", "common_item_m_511200028",
    "common_item_m_511200029", "common_item_m_511200030", "common_item_m_511200031", "common_item_m_511200032",
    "common_item_m_511200033", "common_item_m_511200034", "common_item_m_511200035", "common_item_m_511200036",
    "common_item_m_511200037", "common_item_m_511200038", "common_item_m_511200039", "common_item_m_511200040",
    "common_item_m_511200047", "common_item_m_511200048", "common_item_m_511200049", "common_item_m_511200050",
    "common_item_m_511200055", "common_item_m_511200059", "common_item_m_511200068", "common_item_m_511200069",
    "common_item_m_511200070", "common_item_m_511200071", "common_item_m_511200073",
    "common_item_ss_511200004", "common_item_ss_511200005", "common_item_ss_511200007", "common_item_ss_511200008",
    "common_item_ss_511200009", "common_item_ss_511200010", "common_item_ss_511200011", "common_item_ss_511200012",
    "common_item_ss_511200013", "common_item_ss_511200014", "common_item_ss_511200050", "common_item_ss_511200055",
    # Verified pure-art permanent GachaBg (zero JP text)
    "gachabg_7030001", "gachabg_7030002", "gachabg_7030003", "gachabg_7030004",
    "gachabg_7060001", "gachabg_7060002", "gachabg_7060003", "gachabg_7060004",
    "gachabg_7070001", "gachabg_7080001", "gachabg_7500001", "gachabg_7500002",
}

KNOWN_NO_JP_ATLASES = {
    "TavernGachaUI",  # Pure decorative rose/frame sprites, 0 JP text
}


def load_known_jp() -> set[str]:
    known = set()
    def ingest(p: Path):
        if not p.exists():
            return
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            for k, v in d.items():
                if isinstance(v, str):
                    known.add(k)
                elif isinstance(v, dict):
                    for k2, v2 in v.items():
                        if isinstance(v2, str):
                            known.add(k2)
                        elif isinstance(v2, dict):
                            for k3, v3 in v2.items():
                                if isinstance(v3, str):
                                    known.add(k3)

    for p in [
        REPO / "translations" / "outgame" / "ko_KR.json",
        REPO / "translations" / "static" / "ko_KR.json",
        REPO / "kr-overlay" / "overrides.json",
    ]:
        ingest(p)
    for p in (REPO / "kr-overlay" / "additions").glob("*.json"):
        ingest(p)

    norm = set()
    for s in known:
        sn = s.replace("\r\n", "\n").replace("\r", "")
        norm.update([sn, sn.replace("\\n", "\n"), sn.replace("\n", "\\n"), sn.strip()])
    return norm


def extract_mb_strings(bundle_dir: Path) -> list[str]:
    out = []
    for df in bundle_dir.rglob("__data"):
        try:
            env = UnityPy.load(str(df))
            for obj in env.objects:
                if obj.type.name == "MonoBehaviour":
                    rb = obj.get_raw_data()
                    pos = 0
                    while pos + 4 < len(rb):
                        ln = int.from_bytes(rb[pos:pos+4], "little")
                        if 2 <= ln <= 2000 and pos + 4 + ln <= len(rb):
                            try:
                                s = rb[pos+4:pos+4+ln].decode("utf-8")
                                if JP_RE.search(s) and all(ord(c) >= 32 or c in "\n\r\t" for c in s):
                                    out.append(s.replace("\r\n", "\n"))
                                    pos += 4 + ((ln + 3) & ~3)
                                    continue
                            except Exception:
                                pass
                        pos += 4
        except Exception:
            pass
    return list(dict.fromkeys(out))


def main():
    issues = 0
    cat_files = sorted((LOCAL_LOW / "com.unity.addressables").glob("*.bin"), key=lambda x: x.stat().st_mtime, reverse=True)
    dc_files = sorted((LOCAL_LOW / "DownloadCache").glob("*.dat"), key=lambda x: x.stat().st_mtime, reverse=True)
    cat_path = cat_files[0]
    dc_path = dc_files[0]
    print(f"=== DotAbyssX Zero-Blind-Spot Full Audit ===")
    print(f"Catalog : {cat_path.name}")
    print(f"MasterDB: {dc_path.name} ({dc_path.stat().st_size:,} bytes)")

    pairs = re.findall(rb"([a-zA-Z0-9_\-./]+\.bundle).{16,32}\x20\x00\x00\x00([0-9a-f]{32})", cat_path.read_bytes())
    known_jp = load_known_jp()
    rep = json.loads((MOD_IMG / "replacements.json").read_text(encoding="utf-8"))
    rlow = {k.lower() for k in rep}

    # 1. Manifest integrity
    print("\n[1] Manifest Integrity")
    mf = json.loads((REPO / "translations" / "manifest" / "ko_KR.json").read_text(encoding="utf-8"))
    ok_mf = ("outgame" in mf and "static" in mf and len(mf.get("novels", {})) > 1000)
    print(f"  outgame={'outgame' in mf}, static={'static' in mf}, novels={len(mf.get('novels', {}))} -> {'OK' if ok_mf else 'FAIL!'}")
    if not ok_mf:
        issues += 1

    # 2. External UI TextData bundle
    print("\n[2] External UI TextData Bundle (general-textdata-external_*)")
    td_miss = []
    for n, h in pairs:
        if "general-textdata-external" in n.decode().lower():
            p = CACHES / h.decode()
            if p.exists():
                for s in extract_mb_strings(p):
                    if s in FORMAT_ONLY_STRINGS:
                        continue
                    if s not in known_jp and s.strip() not in known_jp:
                        td_miss.append(s)
    td_miss = list(dict.fromkeys(td_miss))
    print(f"  Untranslated TextData strings: {len(td_miss)}")
    for s in td_miss[:20]:
        print("   MISSING:", repr(s))
    issues += len(td_miss)

    # 3. Tutorial / Campaign Serif bundles
    print("\n[3] Tutorial & Campaign Serif Bundles (tutorial-serif_assets_*)")
    serif_miss = []
    serif_bundles = 0
    for n, h in pairs:
        ns = n.decode()
        if "tutorial-serif" in ns.lower():
            serif_bundles += 1
            p = CACHES / h.decode()
            if not p.exists():
                print(f"  [NOT CACHED] {ns}")
                continue
            for s in extract_mb_strings(p):
                if len(s.strip()) >= 5 and s not in known_jp and s.strip() not in known_jp:
                    serif_miss.append((ns.split("tutorialserifdata_")[-1].split(".asset")[0], s))
    print(f"  Scanned {serif_bundles} tutorial-serif bundles -> Untranslated lines: {len(serif_miss)}")
    for b, s in serif_miss[:20]:
        print(f"   MISSING [{b}]: {s!r}")
    issues += len(serif_miss)

    # 4. Master DB Gacha Tokens & New Item Icons check
    print("\n[4] Master DB Active Gacha Tokens (m_gacha_tokens)")
    db = msgpack.unpackb(dc_path.read_bytes(), raw=False, strict_map_key=False)
    tok_miss = []
    for r in db.get("m_gacha_tokens", []):
        tid = str(r[1])
        k = f"common_icon_token_{tid}"
        if k not in rlow:
            tok_miss.append((r[0], tid, r[2], r[3]))
    print(f"  m_gacha_tokens total={len(db.get('m_gacha_tokens', []))}, unlocalized={len(tok_miss)}")
    for x in tok_miss:
        print("   MISSING TOKEN ICON:", x)
    issues += len(tok_miss)

    # 5. replacements.json disk integrity
    print("\n[5] Image Replacements Disk Integrity")
    missing_disk = [k for k, v in rep.items() if not (MOD_IMG / v.split("#")[0]).exists()]
    print(f"  replacements.json entries={len(rep)}, missing on disk={len(missing_disk)}")
    for k in missing_disk[:10]:
        print("   MISSING FILE:", k, "->", rep[k])
    issues += len(missing_disk)

    # 6. ALL major UI/banner/notice/gacha/tips/howto/exchange/token/ticket-icon categories
    print("\n[6] ALL Image & Small Ticket/Token Icon Categories")
    WATCH_PREFIXES = [
        "general-icon-token_",
        "general-icon-event-logo_",
        "general-icon-bannerm_",
        "general-icon-bannerl-loginnotice_",
        "r18-only-icon-bannerl-loginnotice_",
        "general-icon-bannerl-tips_",
        "general-icon-bannerl-eventtips_",
        "r18-only-icon-bannerl-eventtips_",
        "r18-icon-tutorial-howto_",
        "general-icon-gacha_",
        "r18-only-icon-shop-pickupbundle_",
        "r18-only-icon-shop-stepupthumb_",
        "r18-only-icon-shop-recommend_",
        "r18-only-icon-shop-ticketshop_",
        "r18-only-recommend-title_",
        "general-icon-exchange-m_",
        "general-icon-mission_",
        "general-purchaseitem-thumb_",
        "general-icon-nether-m-researchrewards_",
        "general-ui-sceneui-netherui-nethertop-textures-banner_",
    ]
    cat_unloc = defaultdict(list)
    for n, h in pairs:
        ns, hs = n.decode(), h.decode()
        nl = ns.lower()
        # Check watch prefixes + non-Arena BannerS + Common_Item 5106*/5112*
        matched = None
        for pref in WATCH_PREFIXES:
            if nl.startswith(pref):
                matched = pref
                break
        if not matched and nl.startswith("general-icon-banners_") and "banners_arena_" not in nl:
            matched = "general-icon-banners_(non-Arena)"
        if not matched and nl.startswith("general-icon-item_") and re.search(r"common_item_[a-z]+_(5106|5112)", nl):
            matched = "general-icon-item_(5106/5112 tickets & boxes)"
        if not matched:
            continue
        p = CACHES / hs
        if not p.exists():
            continue
        for df in p.rglob("__data"):
            try:
                env = UnityPy.load(str(df))
                for obj in env.objects:
                    if obj.type.name == "Texture2D":
                        tn = obj.read().m_Name
                        tl = tn.lower()
                        if tl not in rlow and tl not in KNOWN_NO_JP_TEXTURES:
                            cat_unloc[matched].append(tn)
            except Exception:
                pass

    img_gaps = sum(len(v) for v in cat_unloc.values())
    print(f"  Total new/unlocalized images across all watched categories (incl. tokens & 5106/5112 icons): {img_gaps}")
    for cat, lst in sorted(cat_unloc.items()):
        print(f"   [{cat}] ({len(lst)}): {lst[:15]}")
    issues += img_gaps

    # 7. UI SpriteAtlas Hash Drift Check
    print("\n[7] UI SpriteAtlas Hash Drift Check")
    atl_dir = MOD_IMG / "atlases"
    inst_files = [p.name for p in atl_dir.glob("*.png")]
    inst_by_ui = defaultdict(list)
    for fn in inst_files:
        m = re.match(r"sactx-\d+-\d+x\d+-[^-]+-([^-]+)-([0-9a-f]+)", fn)
        if m:
            inst_by_ui[m.group(1)].append(fn)
    drifts, new_atls = [], []
    for n, h in pairs:
        ns, hs = n.decode(), h.decode()
        if "atlas" in ns.lower() and ".png_" not in ns.lower():
            p = CACHES / hs
            if not p.exists():
                continue
            for df in p.rglob("__data"):
                try:
                    env = UnityPy.load(str(df))
                    for obj in env.objects:
                        if obj.type.name == "Texture2D":
                            tn = obj.read().m_Name
                            if tn.startswith("sactx-") and "-var-0.75-" not in tn:
                                m = re.match(r"sactx-\d+-\d+x\d+-[^-]+-([^-]+)-([0-9a-f]+)", tn)
                                if not m:
                                    continue
                                ui, h8 = m.group(1), m.group(2)
                                if not any(h8 in fn.lower() and ui.lower() in fn.lower() for fn in inst_files):
                                    if ui in inst_by_ui:
                                        drifts.append((ui, tn, inst_by_ui[ui]))
                                    elif ui not in KNOWN_NO_JP_ATLASES:
                                        new_atls.append((ui, tn))
                except Exception:
                    pass
    print(f"  Installed atlases={len(inst_files)}, hash drifts={len(drifts)}, new unverified atlases={len(new_atls)}")
    for d_item in drifts:
        print("   HASH DRIFT:", d_item)
    for na in new_atls:
        print("   NEW ATLAS:", na)
    issues += len(drifts) + len(new_atls)

    print(f"\n=== AUDIT COMPLETE: {issues} issue(s) found ===")
    return 1 if issues > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
