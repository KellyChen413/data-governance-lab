"""Level 3：併購整合、App 事件、隱私治理、行銷名單"""
import csv, json, sqlite3, sys, collections
import datetime as dt
from pathlib import Path
from common import *
from level2 import load_crm, cluster, to_tpe, TPE

BASE = Path(sys.argv[1] if len(sys.argv) > 1 else "../raw/dg_lab_student") / "level3"
OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
NOW = dt.datetime.now(TPE).strftime("%Y-%m-%d %H:%M:%S")


def roc_dt(s):
    """民國 'YYY/MM/DD HH:MM' → 西元 'YYYY-MM-DD HH:MM:00'"""
    d, t = s.strip().split()
    return f"{norm_date(d)} {t}:00"


# ---------- 3-1 三來源會員歸戶 ----------
crm = load_crm(BASE / "crm_members.csv")
recs = []
for r in crm:
    recs.append({"rid": r["member_id"], "src": "CRM", "name": r["name"].strip(), "phone_n": r["phone_n"],
                 "email_n": r["email_n"], "birthday": norm_date(r["birthday"]), "city": norm_city(r["city"]),
                 "updated": r["updated_at"], "consent": r["marketing_consent"].strip().upper() == "Y"})
with open(BASE / "lohas_members_big5.csv", encoding="cp950", newline="") as f:
    lohas = list(csv.DictReader(f))
for r in lohas:
    recs.append({"rid": r["會員編號"].strip().upper(), "src": "LOHAS", "name": r["姓名"].strip(),
                 "phone_n": norm_phone(r["手機"]), "email_n": norm_email(r["電子郵件"]),
                 "birthday": norm_date(r["生日"]), "city": None,
                 "updated": roc_dt(r["最後更新"]), "consent": r["同意行銷"].strip() == "是"})

golden, rid2g = {}, {}
for g in cluster(recs):
    ms = [r["rid"] for r in g if r["rid"].startswith("M")]
    gid = min(ms) if ms else min(r["rid"] for r in g)
    latest = max(g, key=lambda r: (r["updated"], r["rid"]))
    by_new = sorted(g, key=lambda r: r["updated"], reverse=True)
    golden[gid] = {
        "golden_id": gid, "name": latest["name"],
        "phone": next((r["phone_n"] for r in by_new if r["phone_n"]), None),
        "email": next((r["email_n"] for r in by_new if r["email_n"]), None),
        "birthday": next((r["birthday"] for r in by_new if r["birthday"]), None),
        "city": next((r["city"] for r in by_new if r["city"]), "未知"),
        "marketing_consent": "Y" if latest["consent"] else "N",
        "consent_source": latest["rid"], "updated_at": latest["updated"],
        "sources": "+".join(sorted({r["src"] for r in g})),
        "source_ids": ",".join(sorted(r["rid"] for r in g)),
        "_recs": g,
    }
    for r in g:
        rid2g[r["rid"]] = gid
ans = {"Q1": len(golden), "Q2": sum(1 for g in golden.values() if g["sources"] == "CRM+LOHAS")}
src_count = collections.Counter(g["sources"] for g in golden.values())
phone2g = {r["phone_n"]: rid2g[r["rid"]] for r in recs if r["phone_n"]}
email2g = {r["email_n"]: rid2g[r["rid"]] for r in recs if r["email_n"]}

# ---------- 3-3 個資請求比對 ----------
with open(BASE / "privacy_requests.csv", encoding="utf-8-sig", newline="") as f:
    reqs = sorted(csv.DictReader(f), key=lambda r: r["request_id"])
deleted, optout, audit, unmatched = set(), set(), [], []
for q in reqs:
    if q["id_type"] == "mobile":
        key = norm_phone(q["identifier"]); gid = phone2g.get(key) if key else None
        shown = mask_phone(key) if key else "（格式無效）"
    else:
        key = norm_email(q["identifier"]); gid = email2g.get(key) if key else None
        shown = mask_email(key) if key else "（格式無效）"
    q["_gid"], q["_shown"] = gid, shown
    if gid is None:
        unmatched.append(q)
    elif q["request_type"] == "DELETE":
        deleted.add(gid)
    else:
        optout.add(gid)
ans["Q3"] = len(deleted)
ans["Q4"] = len(unmatched)

# ---------- 3-2 App 事件 ----------
lines = (BASE / "app_events.jsonl").read_text(encoding="utf-8").split("\n")
quarantine, events, total_lines = [], [], 0
for no, line in enumerate(lines, 1):
    if not line.strip():
        continue
    total_lines += 1
    try:
        d = json.loads(line)
        if not isinstance(d, dict):
            raise ValueError
        if "uid" in d:      # v1
            uid, evt = d["uid"], d["evt"]
            t = dt.datetime.fromtimestamp(int(d["ts"]), dt.timezone.utc)
            ver = "v1"
        else:               # v2
            uid, evt = d["user_id"], d["event_name"]
            t = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone(dt.timezone.utc)
            ver = "v2"
    except Exception:
        quarantine.append((no, line))
        continue
    events.append({"uid": norm_member_no(uid) if uid else None, "evt": evt, "utc": t, "ver": ver})
ans["Q5"] = len(quarantine)
(OUT / "quarantine_app_events.jsonl").write_text("\n".join(l for _, l in quarantine) + "\n", encoding="utf-8")

seen, dedup = set(), []
for e in events:
    k = (e["uid"], e["evt"], e["utc"])
    if k not in seen:
        seen.add(k); dedup.append(e)
ans["Q6"] = len(events) - len(dedup)
for e in dedup:
    e["tpe"] = e["utc"].astimezone(TPE)
    g = rid2g.get(e["uid"]) if e["uid"] else None
    e["gid"] = None if g in deleted else g   # 已刪除會員 → 匿名化
hours = collections.Counter(e["tpe"].hour for e in dedup)
ans["Q7"] = hours.most_common(1)[0][0]
ans["Q8"] = len({e["gid"] for e in dedup if e["gid"] and e["tpe"].strftime("%Y-%m-%d") == "2026-06-15"})
june = [e for e in dedup if e["gid"] and e["tpe"].strftime("%Y-%m") == "2026-06"]
s_view = {e["gid"] for e in june if e["evt"] == "view_product"}
s_cart = {e["gid"] for e in june if e["evt"] == "add_to_cart"} & s_view
s_chk = {e["gid"] for e in june if e["evt"] == "checkout"} & s_cart
ans["Q9"] = len(s_chk)

# ---------- 交易（含匿名化） ----------
ec = json.load(open(BASE / "ec_orders.json", encoding="utf-8"))["orders"]
fact = []
for o in ec:
    b = o["buyer"]
    e, p = norm_email(b.get("email")), norm_phone(b.get("mobile"))
    gid = email2g.get(e) if e else None
    if gid is None and p:
        gid = phone2g.get(p)
    t = to_tpe(o["order_time"]).strftime("%Y-%m-%d %H:%M:%S")
    for i, it in enumerate(o["items"]):
        fact.append(["EC", o["order_no"], i + 1, t, gid, it["sku"], it["qty"], it["qty"] * it["unit_price"],
                     o["status"], int(o["status"] == "paid")])
db = sqlite3.connect(BASE / "pos.db")
stores = {s for (s,) in db.execute("select store_id from stores")}
price = dict(db.execute("select sku, list_price from products"))
for tid, sid, mno, tt, typ, sku, qty, amt in db.execute("select * from pos_transactions"):
    gid = rid2g.get(norm_member_no(mno)) if mno and str(mno).strip() else None
    valid = int(sid in stores and not (typ == "SALE" and qty <= 0))
    fact.append(["POS", tid, 1, to_tpe(tt).strftime("%Y-%m-%d %H:%M:%S"), gid, sku, qty, qty * price[sku], typ, valid])

before = {
    "golden_member": len(golden),
    "fact_sales_rows_of_deleted": sum(1 for f in fact if f[4] in deleted),
    "app_events_rows_of_deleted": sum(1 for e in dedup if rid2g.get(e["uid"]) in deleted),
}
affected = collections.Counter()
for f in fact:
    if f[4] in deleted:
        affected[(f[4], "fact_sales")] += 1
        f[4] = None
for e in dedup:
    g = rid2g.get(e["uid"])
    if g in deleted:
        affected[(g, "app_events")] += 1

# ---------- 行銷名單 ----------
active = {f[4] for f in fact if f[4] and f[3].startswith("2026-06") and f[9] == 1
          and ((f[0] == "EC") or (f[0] == "POS" and f[8] == "SALE"))}
active |= {e["gid"] for e in june}
mkt = sorted(g for g, v in golden.items()
             if v["marketing_consent"] == "Y" and g not in deleted and g not in optout and g in active)
ans["Q10"] = len(mkt)

# ---------- 輸出 ----------
dbp = OUT / "governed.db"
dbp.unlink(missing_ok=True)
o = sqlite3.connect(dbp)
gcols = ["golden_id", "name", "phone", "email", "birthday", "city", "marketing_consent",
         "consent_source", "updated_at", "sources", "source_ids"]
o.execute(f"create table golden_member ({', '.join(gcols)}, primary key(golden_id))")
o.executemany(f"insert into golden_member values ({','.join('?' * len(gcols))})",
              [[v[c] for c in gcols] for g, v in golden.items() if g not in deleted])
o.execute("create table fact_sales (channel, txn_ref, line_no, txn_time, golden_id, sku, qty, amount, status, is_valid)")
o.executemany("insert into fact_sales values (?,?,?,?,?,?,?,?,?,?)", fact)
o.execute("create table app_events (golden_id, event_name, event_time_utc, event_time_tpe, src_version)")
o.executemany("insert into app_events values (?,?,?,?,?)",
              [(e["gid"], e["evt"], e["utc"].strftime("%Y-%m-%dT%H:%M:%SZ"), e["tpe"].strftime("%Y-%m-%d %H:%M:%S"), e["ver"]) for e in dedup])
o.execute("create table marketing_list (golden_id primary key)")
o.executemany("insert into marketing_list values (?)", [(g,) for g in mkt])
o.execute("create table privacy_audit (request_id, request_type, request_date, identifier_masked, result, golden_id_hash, affected, processed_at)")
import hashlib
for q in reqs:
    gid = q["_gid"]
    if gid is None:
        res, aff = "UNMATCHED", "0"
    elif q["request_type"] == "DELETE":
        res = "DELETED"
        aff = f"golden_member 1；member records {len(golden[gid]['_recs'])}；fact_sales {affected[(gid, 'fact_sales')]}；app_events {affected[(gid, 'app_events')]}"
    else:
        res = "OPTED_OUT"
        aff = "marketing_list 排除"
    h = hashlib.sha256(gid.encode()).hexdigest()[:10] if gid else None
    o.execute("insert into privacy_audit values (?,?,?,?,?,?,?,?)",
              (q["request_id"], q["request_type"], q["request_date"], q["_shown"], res, h, aff, NOW))
o.commit()

after = {
    "golden_member": o.execute("select count(*) from golden_member").fetchone()[0],
    "deleted_ids_in_golden": o.execute(f"select count(*) from golden_member where golden_id in ({','.join('?' * len(deleted))})", list(deleted)).fetchone()[0],
    "deleted_ids_in_fact_sales": o.execute(f"select count(*) from fact_sales where golden_id in ({','.join('?' * len(deleted))})", list(deleted)).fetchone()[0],
    "deleted_ids_in_app_events": o.execute(f"select count(*) from app_events where golden_id in ({','.join('?' * len(deleted))})", list(deleted)).fetchone()[0],
    "deleted_ids_in_marketing": o.execute(f"select count(*) from marketing_list where golden_id in ({','.join('?' * len(deleted))})", list(deleted)).fetchone()[0],
    "optout_in_marketing": o.execute(f"select count(*) from marketing_list where golden_id in ({','.join('?' * len(optout))})", list(optout)).fetchone()[0],
}

stats = {
    "src_count": src_count, "lohas_rows": len(lohas), "crm_rows": len(crm),
    "events": {"total_lines": total_lines, "bad": len(quarantine), "parsed": len(events),
               "dups": ans["Q6"], "after_dedup": len(dedup),
               "anonymous": sum(1 for e in dedup if e["uid"] is None),
               "v1": sum(1 for e in dedup if e["ver"] == "v1"), "v2": sum(1 for e in dedup if e["ver"] == "v2")},
    "hours": sorted(hours.items()),
    "funnel": [len(s_view), len(s_cart), len(s_chk)],
    "privacy": {"deleted": len(deleted), "optout": len(optout),
                "unmatched": [(q["request_id"], q["request_type"], q["id_type"], q["_shown"]) for q in unmatched]},
    "proof_before": before, "proof_after": after,
    "audit": o.execute("select * from privacy_audit order by request_id").fetchall(),
    "marketing": len(mkt),
}
json.dump(ans, open(OUT / "answers_level3.json", "w"), ensure_ascii=False)
json.dump(stats, open(OUT / "stats_level3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(ans)
