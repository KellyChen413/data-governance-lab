"""Level 1 完整練習腳本：標準化（1-3）、城市分析（1-5）並產出 answers_level1.json"""
import csv
import datetime as dt
import json
import re
import sqlite3

CSV_PATH = "../level1/crm_members.csv"
DB_PATH = "../level1/pos.db"
EXPORT_DATE = "2026-11-30"


# === 公司資料標準 STD-01 ~ STD-05 ===
def norm_phone(v: str):
    """STD-01：只留數字，886 開頭改 0，須為 09 + 8 碼"""
    d = re.sub(r"\D", "", v or "")
    if d.startswith("886"):
        d = "0" + d[3:]
    return d if re.fullmatch(r"09\d{8}", d) else None


def norm_email(v: str):
    """STD-02：去空白、小寫，須符合基本 Email 格式"""
    s = (v or "").strip().lower()
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", s) else None


def norm_date(v: str):
    """STD-03：支援西元三種格式與民國年，並驗證日期合法性"""
    s = (v or "").strip()
    m = (
        re.fullmatch(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", s)
        or re.fullmatch(r"(\d{4})(\d{2})(\d{2})", s)
        or re.fullmatch(r"(\d{2,3})[/.](\d{1,2})[/.](\d{1,2})", s)
    )
    if not m:
        return None
    y, mo, d = map(int, m.groups())
    if y < 1911:
        y += 1911
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


def norm_gender(v: str) -> str:
    """STD-04：M/男/1/male -> M；F/女/2/female -> F；其他 -> U"""
    s = (v or "").strip().lower()
    if s in ("m", "男", "1", "male"):
        return "M"
    if s in ("f", "女", "2", "female"):
        return "F"
    return "U"


CITY_MAP = {
    "台北": "臺北市", "台北市": "臺北市", "臺北市": "臺北市", "taipei": "臺北市", "tpe": "臺北市",
    "新北": "新北市", "新北市": "新北市", "new taipei": "新北市",
    "桃園": "桃園市", "桃園市": "桃園市", "taoyuan": "桃園市",
    "台中": "臺中市", "台中市": "臺中市", "臺中市": "臺中市", "taichung": "臺中市",
    "台南": "臺南市", "台南市": "臺南市", "臺南市": "臺南市", "tainan": "臺南市",
    "高雄": "高雄市", "高雄市": "高雄市", "kaohsiung": "高雄市",
}


def norm_city(v: str) -> str:
    """STD-05：統一為六都正體名稱，空白為「未知」"""
    s = (v or "").strip()
    if not s:
        return "未知"
    return CITY_MAP.get(s.lower(), CITY_MAP.get(s, "未知"))


def norm_level(v: str) -> str:
    """會員等級統一為：一般／銀卡／金卡"""
    s = (v or "").strip().lower()
    if s in ("銀卡", "silver"):
        return "銀卡"
    if s in ("金卡", "gold"):
        return "金卡"
    return "一般"


def main():
    # 1. 讀取並移除完全重複列
    with open(CSV_PATH, encoding="utf-8") as f:
        raw = list(csv.DictReader(f))

    seen, uniq = set(), []
    for r in raw:
        k = tuple(r.values())
        if k not in seen:
            seen.add(k)
            uniq.append(r)

    q1 = len(raw)
    q2 = len(raw) - len(uniq)
    q3 = sum(1 for r in uniq if r["email"].strip() and not norm_email(r["email"]))
    q4 = sum(1 for r in uniq if r["phone"].strip() and not norm_phone(r["phone"]))
    q5 = sum(1 for r in uniq if r["birthday"].strip() and not norm_date(r["birthday"]))
    q6 = sum(1 for r in uniq if (norm_date(r["join_date"]) or "") > EXPORT_DATE)

    # 2. 標準化每一筆資料
    std = []
    for r in uniq:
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

    # 3. 去除重複註冊：鍵值=有效手機 -> 否則有效 Email -> 都無不去重
    #    同鍵保留 join_date 最早；同日取 member_id 較小者
    best = {}
    for r in std:
        if r["phone"]:
            k = ("phone", r["phone"])
        elif r["email"]:
            k = ("email", r["email"])
        else:
            k = ("self", r["member_id"])

        cur = best.get(k)
        # 用 (join_date, member_id) 比大小，空入會日給 "9999" 排最後
        if cur is None or (r["join_date"] or "9999", r["member_id"]) < (cur["join_date"] or "9999", cur["member_id"]):
            best[k] = r

    clean = sorted(best.values(), key=lambda x: x["member_id"])
    q7 = len(clean)

    # 4. 輸出 clean_members.csv
    with open("clean_members.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(clean[0].keys()))
        w.writeheader()
        w.writerows(clean)

    # 5. 1-5 城市分析：統計各城市會員數與 OPEN 門市數
    mem_by_city = {}
    for r in clean:
        mem_by_city[r["city"]] = mem_by_city.get(r["city"], 0) + 1

    con = sqlite3.connect(DB_PATH)
    open_stores = {}
    for (city_raw,) in con.execute("SELECT city FROM stores WHERE status = 'OPEN'"):
        c = norm_city(city_raw)
        open_stores[c] = open_stores.get(c, 0) + 1
    con.close()

    print("=== 1-5 各城市會員與營業門市分析 ===")
    print(f"{'城市':6s} {'會員數':>6s} {'OPEN門市':>8s} {'每店平均':>8s}")
    for c in ["臺北市", "新北市", "桃園市", "臺中市", "臺南市", "高雄市", "未知"]:
        m = mem_by_city.get(c, 0)
        s = open_stores.get(c, 0)
        avg = f"{m / s:.1f}" if s else "—"
        print(f"{c:6s} {m:6d} {s:8d} {avg:>8s}")

    q8 = mem_by_city["臺北市"]
    q9 = round(mem_by_city["高雄市"] / open_stores["高雄市"], 1)

    # 6. 輸出 answers_level1.json 給 self_check.py 驗證
    ans = {"Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4, "Q5": q5, "Q6": q6, "Q7": q7, "Q8": q8, "Q9": q9}
    with open("answers_level1.json", "w", encoding="utf-8") as f:
        json.dump(ans, f, ensure_ascii=False)
    print("\nanswers_level1.json =", json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
