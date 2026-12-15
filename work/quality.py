"""資料品質計分卡（2-3）＋ 品質關卡（3-4 使用）"""
import csv, json, sqlite3, sys, collections
from pathlib import Path
from common import *

BASE = Path(sys.argv[1] if len(sys.argv) > 1 else "../raw/dg_lab_student") / "level2"
OUT = Path(__file__).parent / "out"

with open(BASE / "crm_members.csv", encoding="utf-8-sig", newline="") as f:
    crm = list(csv.DictReader(f))
db = sqlite3.connect(BASE / "pos.db")
stores = {s for (s,) in db.execute("select store_id from stores")}
price = dict(db.execute("select sku, list_price from products"))
txns = db.execute("select * from pos_transactions").fetchall()
crm_ids = {norm_member_no(r["member_id"]) for r in crm}
ec = json.load(open(BASE / "ec_orders.json", encoding="utf-8"))["orders"]
golden = sqlite3.connect(OUT / "integrated.db").execute("select count(*) from golden_member").fetchone()[0]

phones = [r for r in crm if r["mobile"].strip()]
emails = [r for r in crm if r["email"].strip()]
members = [t for t in txns if t[2] and str(t[2]).strip()]

# (編號, 規則, 面向, 檢查筆數, 通過筆數, 門檻, 嚴重度, 處理方式, 主責角色)
rules = [
    ("DQ-01", "CRM Email 有值者須符合 STD-02", "有效性", len(emails), sum(1 for r in emails if norm_email(r["email"])), 0.995, "中",
     "前端即時驗證格式；無效值設 NULL 並通知會員補正", "業務資料管家（CRM）"),
    ("DQ-02", "CRM 生日須可解析為有效日期（STD-03）", "有效性", len(crm), sum(1 for r in crm if norm_date(r["birthday"])), 0.98, "低",
     "日期選擇器取代自由輸入", "業務資料管家（CRM）"),
    ("DQ-03", "CRM 紀錄不得為同一人重複註冊（golden 數／紀錄數）", "唯一性", len(crm), golden, 0.95, "中",
     "註冊時以手機／Email 查重；既有重複走歸戶", "業務資料管家（CRM）"),
    ("DQ-04", "CRM 紀錄至少有一個有效聯絡方式（手機或 Email）", "完整性", len(crm),
     sum(1 for r in crm if norm_phone(r["mobile"]) or norm_email(r["email"])), 0.98, "高",
     "必填欄位控管；缺漏者不可歸戶、列入補件清單", "資料所有者（會員營運）"),
    ("DQ-05", "POS 金額 = 數量 × 牌價", "準確性", len(txns), sum(1 for t in txns if t[7] == t[6] * price.get(t[5], 0)), 0.97, "高",
     "營收一律以牌價重算；差異交易回報門市與財會", "資料工程師／財會"),
    ("DQ-06", "POS 門市代碼須存在於門市主檔", "一致性", len(txns), sum(1 for t in txns if t[1] in stores), 0.97, "高",
     "主檔先於交易建檔；無效門市交易隔離不計營收", "DBA／門市營運"),
    ("DQ-07", "POS SALE 數量須 > 0", "有效性", sum(1 for t in txns if t[4] == "SALE"),
     sum(1 for t in txns if t[4] == "SALE" and t[6] > 0), 0.98, "高",
     "POS 端阻擋；錯誤列隔離不計營收", "資料工程師"),
    ("DQ-08", "POS 會員編號須對應 CRM 會員", "一致性", len(members),
     sum(1 for t in members if norm_member_no(t[2]) in crm_ids), 0.98, "中",
     "收銀機掃描會員卡取代手輸；查無會員者人工覆核", "業務資料管家（門市）"),
    ("DQ-09", "CRM 資料於 2026-06-30 前 12 個月內有更新", "及時性", len(crm),
     sum(1 for r in crm if "2025-07-01" <= r["updated_at"][:10] <= "2026-06-30"), 0.80, "低",
     "每年寄送資料更新提醒；過期資料降低行銷優先度", "資料所有者（會員營運）"),
    ("DQ-10", "電商訂單時間須帶時區", "及時性", len(ec),
     sum(1 for o in ec if o["order_time"][-6:] in ("+08:00",) or o["order_time"].endswith("Z")), 0.99, "中",
     "API 規格強制 ISO 8601 含時區", "資料工程師"),
]

import os
STRICT = os.environ.get("DQ_STRICT") == "1"   # 示範用：把高嚴重度門檻拉到 99.5%
scorecard, failed_high = [], []
for no, rule, dim, n, ok, th, sev, act, owner in rules:
    if STRICT and sev == "高":
        th = 0.995
    rate = ok / n if n else 1
    light = "🟢" if rate >= th else ("🟡" if rate >= th - 0.05 else "🔴")
    scorecard.append({"id": no, "rule": rule, "dimension": dim, "checked": n, "passed": ok,
                      "rate": round(rate * 100, 2), "threshold": round(th * 100, 1), "light": light,
                      "severity": sev, "action": act, "owner": owner})
    if sev == "高" and rate < th:
        failed_high.append(f"{no} {rule}：{rate:.2%} < 門檻 {th:.1%}")

json.dump(scorecard, open(OUT / "scorecard.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    for s in scorecard:
        print(s["id"], s["dimension"], s["checked"], s["passed"], f'{s["rate"]}%', f'{s["threshold"]}%', s["light"], s["severity"])
    if failed_high:
        print("品質關卡未通過：\n  " + "\n  ".join(failed_high), file=sys.stderr)
        sys.exit(2)
