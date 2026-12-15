"""Level 2：全通路單一會員視圖（歸戶、電商比對、POS 檢核、營收）"""
import csv, json, sqlite3, sys, collections
import datetime as dt
from pathlib import Path
from common import *

BASE = Path(sys.argv[1] if len(sys.argv) > 1 else "../raw/dg_lab_student") / "level2"
OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
TPE = dt.timezone(dt.timedelta(hours=8))


def to_tpe(s):
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:          # 無時區者視為台北時間
        t = t.replace(tzinfo=TPE)
    return t.astimezone(TPE)


def load_crm(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["member_id"] = norm_member_no(r["member_id"])
        r["phone_n"] = norm_phone(r["mobile"])
        r["email_n"] = norm_email(r["email"])
    return rows


def cluster(records, key_id="rid"):
    """有效手機或 Email 任一相同即同一人（遞移）"""
    uf = UnionFind()
    for r in records:
        uf.find(("id", r[key_id]))
        if r.get("phone_n"):
            uf.union(("id", r[key_id]), ("p", r["phone_n"]))
        if r.get("email_n"):
            uf.union(("id", r[key_id]), ("e", r["email_n"]))
    groups = collections.defaultdict(list)
    for r in records:
        groups[uf.find(("id", r[key_id]))].append(r)
    return list(groups.values())


def build():
    crm = load_crm(BASE / "crm_members.csv")
    for r in crm:
        r["rid"] = r["member_id"]
    clusters = cluster(crm)
    golden, mid2g = [], {}
    for g in clusters:
        gid = min(r["member_id"] for r in g)
        latest = max(g, key=lambda r: (r["updated_at"], r["member_id"]))
        golden.append({
            "golden_id": gid, "name": latest["name"].strip(),
            "gender": norm_gender(latest["gender"]), "birthday": norm_date(latest["birthday"]),
            "phone": latest["phone_n"] or next((r["phone_n"] for r in sorted(g, key=lambda r: r["updated_at"], reverse=True) if r["phone_n"]), None),
            "email": latest["email_n"] or next((r["email_n"] for r in sorted(g, key=lambda r: r["updated_at"], reverse=True) if r["email_n"]), None),
            "city": norm_city(latest["city"]), "updated_at": latest["updated_at"],
            "marketing_consent": latest["marketing_consent"], "n_records": len(g),
            "source_ids": ",".join(sorted(r["member_id"] for r in g)),
        })
        for r in g:
            mid2g[r["member_id"]] = gid
    phone2g = {r["phone_n"]: mid2g[r["member_id"]] for r in crm if r["phone_n"]}
    email2g = {r["email_n"]: mid2g[r["member_id"]] for r in crm if r["email_n"]}
    return crm, golden, mid2g, phone2g, email2g


if __name__ == "__main__":
    crm, golden, mid2g, phone2g, email2g = build()
    ans = {"Q1": len(golden)}
    stats = {"crm_rows": len(crm), "golden": len(golden),
             "merged_clusters": sum(1 for g in golden if g["n_records"] > 1)}

    # ---- 電商 ----
    ec = json.load(open(BASE / "ec_orders.json", encoding="utf-8"))["orders"]
    fact, matched, guests = [], 0, []
    for o in ec:
        b = o["buyer"]
        e, p = norm_email(b.get("email")), norm_phone(b.get("mobile"))
        gid = email2g.get(e) if e else None
        if gid is None and p:
            gid = phone2g.get(p)
        if gid:
            matched += 1
        else:
            guests.append({"rid": o["order_no"], "email_n": e, "phone_n": p})
        t = to_tpe(o["order_time"])
        for i, it in enumerate(o["items"]):
            fact.append(("EC", o["order_no"], i + 1, t.strftime("%Y-%m-%d %H:%M:%S"), gid,
                         it["sku"], it["qty"], it["qty"] * it["unit_price"], o["status"], 1 if o["status"] == "paid" else 0))
    ans["Q2"] = matched
    ans["Q3"] = len(cluster(guests))
    stats["ec_orders"] = len(ec)
    stats["ec_status"] = collections.Counter(o["status"] for o in ec)

    # ---- POS ----
    db = sqlite3.connect(BASE / "pos.db")
    stores = {s for (s,) in db.execute("select store_id from stores")}
    price = dict(db.execute("select sku, list_price from products"))
    txns = db.execute("select txn_id, store_id, member_no, txn_time, txn_type, sku, qty, amount from pos_transactions").fetchall()
    bad_store = bad_row = mismatch = no_member = 0
    for tid, sid, mno, tt, typ, sku, qty, amt in txns:
        bs = sid not in stores
        br = typ == "SALE" and qty <= 0
        bad_store += bs; bad_row += br
        if amt != qty * price.get(sku, 0):
            mismatch += 1
        gid = None
        if mno and str(mno).strip():
            m = norm_member_no(mno)
            gid = mid2g.get(m)
            if gid is None:
                no_member += 1
        valid = 0 if (bs or br) else 1
        fact.append(("POS", tid, 1, to_tpe(tt).strftime("%Y-%m-%d %H:%M:%S"), gid, sku, qty,
                     qty * price[sku], typ, valid))
    ans.update(Q4=bad_store, Q5=mismatch, Q6=no_member)
    stats.update(pos_txns=len(txns), pos_bad_row=bad_row)

    # ---- 輸出 integrated.db ----
    idb_path = OUT / "integrated.db"
    idb_path.unlink(missing_ok=True)
    idb = sqlite3.connect(idb_path)
    cols = list(golden[0])
    idb.execute(f"create table golden_member ({', '.join(c + (' TEXT PRIMARY KEY' if c == 'golden_id' else '') for c in cols)})")
    idb.executemany(f"insert into golden_member values ({','.join('?' * len(cols))})", [tuple(g.values()) for g in golden])
    idb.execute("""create table fact_sales (channel TEXT, txn_ref TEXT, line_no INT, txn_time TEXT,
                   golden_id TEXT, sku TEXT, qty INT, amount INT, status TEXT, is_valid INT)""")
    idb.executemany("insert into fact_sales values (?,?,?,?,?,?,?,?,?,?)", fact)
    idb.commit()

    q = lambda s: idb.execute(s).fetchall()
    ans["Q7"] = q("select sum(amount) from fact_sales where channel='EC' and is_valid=1 and substr(txn_time,1,7)='2026-03'")[0][0]
    ans["Q8"] = q("select sum(amount) from fact_sales where channel='POS' and is_valid=1 and txn_time between '2026-01-01' and '2026-07-01'")[0][0]
    ans["Q9"] = q("""select count(*) from (
        select golden_id from fact_sales where channel='EC' and is_valid=1 and golden_id is not null
        intersect
        select golden_id from fact_sales where channel='POS' and is_valid=1 and status='SALE' and golden_id is not null)""")[0][0]
    top = q("""select f.golden_id, g.name, sum(f.amount) s from fact_sales f join golden_member g using(golden_id)
               where f.is_valid=1 group by 1 order by s desc limit 10""")
    ans["Q10"] = top[0][0]

    stats["monthly"] = q("""select substr(txn_time,1,7) m,
        sum(case when channel='EC' then amount else 0 end), sum(case when channel='POS' then amount else 0 end), sum(amount)
        from fact_sales where is_valid=1 group by 1 order by 1""")
    stats["top10"] = [(gid, mask_name(n), s) for gid, n, s in top]
    stats["omni_ratio"] = round(ans["Q9"] / len(golden) * 100, 1)
    stats["merge_examples"] = [
        {"golden_id": g["golden_id"], "source_ids": g["source_ids"],
         "masked": [(r["member_id"], mask_name(r["name"]), mask_phone(r["phone_n"]), mask_email(r["email_n"]), r["updated_at"])
                    for r in crm if mid2g[r["member_id"]] == g["golden_id"]]}
        for g in sorted((g for g in golden if g["n_records"] > 2), key=lambda g: g["golden_id"])[:1]
        + sorted((g for g in golden if g["n_records"] == 2), key=lambda g: g["golden_id"])[:1]]
    json.dump(ans, open(OUT / "answers_level2.json", "w"), ensure_ascii=False)
    json.dump(stats, open(OUT / "stats_level2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(ans)
