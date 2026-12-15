"""Level 1：會員資料健檢"""
import csv, json, sqlite3, sys, collections
from pathlib import Path
from common import *

BASE = Path(sys.argv[1] if len(sys.argv) > 1 else "../raw/dg_lab_student")
OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
EXPORT_DATE = "2026-11-30"

with open(BASE / "level1/crm_members.csv", encoding="utf-8-sig", newline="") as f:
    rd = csv.reader(f)
    header = next(rd)
    raw = [tuple(r) for r in rd]

ans = {"Q1": len(raw)}
seen, rows = set(), []
for r in raw:
    if r not in seen:
        seen.add(r)
        rows.append(dict(zip(header, r)))
ans["Q2"] = len(raw) - len(rows)

# 1-2 剖析
prof = {"rows_raw": len(raw), "rows_dedup": len(rows), "null": {}, "distinct": {}}
for c in header:
    n = sum(1 for r in rows if not r[c].strip())
    prof["null"][c] = [n, round(n / len(rows), 4)]
for c in ("gender", "city", "member_level"):
    prof["distinct"][c] = collections.Counter(r[c] for r in rows).most_common()

bad_email = [r for r in rows if r["email"].strip() and not norm_email(r["email"])]
bad_phone = [r for r in rows if r["phone"].strip() and not norm_phone(r["phone"])]
bad_bday = [r for r in rows if r["birthday"].strip() and not norm_date(r["birthday"])]
late_join = [r for r in rows if (norm_date(r["join_date"]) or "") > EXPORT_DATE]
ans.update(Q3=len(bad_email), Q4=len(bad_phone), Q5=len(bad_bday), Q6=len(late_join))
prof["examples"] = {
    "bad_email": [mask_email(r["email"].strip()) if "@" in r["email"] else r["email"][:2] + "***" for r in bad_email[:5]],
    "bad_phone": [r["phone"][:4] + "***" for r in bad_phone[:5]],
    "bad_birthday": [r["birthday"] for r in bad_bday],
    "late_join": [r["join_date"] for r in late_join],
}

# 1-3 標準化
std = []
for r in rows:
    std.append({
        "member_id": r["member_id"].strip(),
        "name": r["name"].strip(),
        "gender": norm_gender(r["gender"]),
        "birthday": norm_date(r["birthday"]),
        "phone": norm_phone(r["phone"]),
        "email": norm_email(r["email"]),
        "city": norm_city(r["city"]),
        "join_date": norm_date(r["join_date"]),
        "member_level": norm_level(r["member_level"]),
    })

def key(r):
    if r["phone"]:
        return ("phone", r["phone"])
    if r["email"]:
        return ("email", r["email"])
    return ("self", r["member_id"])

best = {}
for r in std:
    k = key(r)
    cur = best.get(k)
    if cur is None or (r["join_date"] or "9999", r["member_id"]) < (cur["join_date"] or "9999", cur["member_id"]):
        best[k] = r
clean = sorted(best.values(), key=lambda r: r["member_id"])
ans["Q7"] = len(clean)
prof["dup_registration_removed"] = len(std) - len(clean)

with open(OUT / "clean_members.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(clean[0]))
    w.writeheader(); w.writerows(clean)

# 1-5 分析
db = sqlite3.connect(BASE / "level1/pos.db")
stores = db.execute("select store_id, city, status from stores").fetchall()
open_by_city = collections.Counter(norm_city(c) for _, c, s in stores if s == "OPEN")
mem_by_city = collections.Counter(r["city"] for r in clean)
analysis = []
for c in sorted(set(mem_by_city) | set(open_by_city)):
    n, s = mem_by_city.get(c, 0), open_by_city.get(c, 0)
    analysis.append([c, n, s, round(n / s, 1) if s else None])
prof["analysis"] = analysis
ans["Q8"] = mem_by_city["臺北市"]
ans["Q9"] = round(mem_by_city["高雄市"] / open_by_city["高雄市"], 1)

json.dump(ans, open(OUT / "answers_level1.json", "w"), ensure_ascii=False)
json.dump(prof, open(OUT / "profile_level1.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(ans)
