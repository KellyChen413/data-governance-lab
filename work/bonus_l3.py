"""加分：CRM Email 損毀導致未歸戶的樂活會員 → 姓名 + 生日輔助比對（輸出候選清單供人工覆核）"""
import csv, json, sys, sqlite3
from pathlib import Path
from common import *
BASE = Path(sys.argv[1] if len(sys.argv) > 1 else "../raw/dg_lab_student") / "level3"
OUT = Path(__file__).parent / "out"
crm = list(csv.DictReader(open(BASE / "crm_members.csv", encoding="utf-8-sig")))
lohas = list(csv.DictReader(open(BASE / "lohas_members_big5.csv", encoding="cp950")))
g = sqlite3.connect(OUT / "governed.db")
lohas_only = {r[0] for r in g.execute("select golden_id from golden_member where sources='LOHAS'")}
bad = [r for r in crm if r["email"].strip() and not norm_email(r["email"])]
idx = {(r["name"].strip(), norm_date(r["birthday"])): r for r in crm}
cands = []
for l in lohas:
    lid = l["會員編號"].strip()
    if lid not in lohas_only:
        continue
    c = idx.get((l["姓名"].strip(), norm_date(l["生日"])))
    if c:
        ce, le = c["email"].strip().lower(), norm_email(l["電子郵件"])
        broken = not norm_email(c["email"])
        prefix = bool(le and broken and le.startswith(ce.rstrip("@").split("@")[0]))
        cands.append({"lohas_id": lid, "crm_id": norm_member_no(c["member_id"]), "name": mask_name(c["name"]),
                      "crm_email_broken": broken, "email_prefix_match": prefix,
                      "crm_email_masked": (ce[:1] + "***" + ce[-1:]) if ce else "", "lohas_email": mask_email(le)})
json.dump({"crm_bad_email": len(bad), "candidates": cands}, open(OUT / "bonus_l3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(bad), len(cands)); [print(c) for c in cands]
