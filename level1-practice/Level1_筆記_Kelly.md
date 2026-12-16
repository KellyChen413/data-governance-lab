---
title: 資料治理 LAB 成果報告_Kelly
tags: 資料治理, LAB, 交付
---

# 資料治理 LAB 成果報告_Kelly

| 項目 | 內容 |
|---|---|
| 姓名／組員 | Kelly |
| 完成等級 | ⭐（含加分題，持續推進至 ⭐⭐⭐） |
| 使用工具 | Ubuntu 26.04.1 LTS + Python 3.14.4（僅標準函式庫：csv、json、sqlite3、datetime、re）+ sqlite3 CLI |
| 程式碼連結 | https://github.com/KellyChen413/data-governance-lab |
| self_check 結果 | Level 1：**9/9** |

[TOC]

---

## 環境建置

使用 **Ubuntu 26.04.1 LTS** 虛擬機（透過 Windows PowerShell `scp` 傳檔、`ssh` 連線操作）：

```bash!
unzip ~/dg_lab_student.zip
cd ~/dg_lab_student
bash setup.sh
```

:::success
![image](https://hackmd.io/_uploads/HyMrSJlbme.png)
:::

---

## 0. 摘要（給老闆看的 5 行）

- **有多少會員？** Level 1 會員資料健檢將 200 筆原始紀錄移除完全重複與重複註冊後，整理出 **180 位**乾淨會員（後續 Level 2～3 整合全通路與樂活藥妝後將同步更新總數）。
- **門市服務量能：** 高雄市每家營業中門市平均服務 **20.5 位**會員，為臺北市（5.8 位）的 3.5 倍，可優先評估高雄展店或補強人力。
- **資料品質現況：** CRM 欄位普遍存在格式不統一（性別 8 種、城市 22 種、等級 5 種）與無效值（無效 Email 4 筆、無效手機 2 筆、不存在生日 3 筆、未來入會日 3 筆），已訂定 STD-01～05 標準化規則並提出前端檢核建議。

---

## ⭐ Level 1｜會員資料健檢

### 1-1 資料盤點

拿到資料時先釐清手上有哪些資料檔、格式、筆數、欄位與欄位意義。目前共有 `crm_members.csv` 與 `pos.db` 兩個檔案，以下依序盤點：

- **盤點 `crm_members.csv`**

```bash!
cd ~/dg_lab/work
file ../level1/crm_members.csv       # 偵測檔案真實格式與編碼
wc -l ../level1/crm_members.csv      # 統計總行數（含標題列，資料筆數為 201 - 1 = 200）
head -n 1 ../level1/crm_members.csv  # 只印第 1 行欄位名稱（避免露出個資）
```

:::success
![image](https://hackmd.io/_uploads/HkVxT1e-7g.png)
:::

- **盤點 `pos.db`**

因為檔案為 SQLite 二進位資料庫檔，使用 `sqlite3` 查看表結構與前 10 筆內容：

```bash!
sqlite3 ../level1/pos.db ".tables"                                          # 列出所有資料表名稱
sqlite3 ../level1/pos.db ".schema stores"                                   # 查看 stores 表結構
sqlite3 ../level1/pos.db "SELECT COUNT(*) FROM stores;"                     # 查詢總筆數
sqlite3 -header -column ../level1/pos.db "SELECT * FROM stores LIMIT 10;"   # 表格化印出前 10 筆
```

:::success
![image](https://hackmd.io/_uploads/r17MCylbmx.png)
:::

- **小結**

| 來源 | 格式 | 筆數 | 欄位 | 說明 |
|---|---|---:|---|---|
| crm_members.csv | CSV（UTF-8） | 200 | member_id, name, gender, birthday, phone, email, city, join_date, member_level | CRM 會員匯出檔（匯出日 2026-11-30），一列代表一筆註冊紀錄 |
| pos.db / stores | SQLite | 20 | store_id, store_name, city, open_date, status | 門市主檔，status 為 OPEN 或 CLOSED |

**盤點觀察**：
- `crm_members.csv` 原始共 201 行（扣除 1 行標題列後為 200 筆）；`member_id` 為 `M` + 5 碼，其餘欄位品質將於 1-2 深入剖析。
- `stores` 表已觀察到兩個處理重點：`city` 寫法不統一（混用 `臺北市／台北`、`Taoyuan／桃園`、`Taichung／臺中市`），且 `status` 含 `CLOSED`，分析營業中門市時需先篩選 `OPEN` 並統一城市名稱。

---

### 1-2 資料剖析

先移除 **12 筆**完全重複列，剩 **188 筆**，以下剖析皆以這 188 筆為基礎。

- **1-2-1：用 SQLite 看重複列與類別欄位分布**

```bash!
# 匯入 CSV 到暫存 SQLite
rm -f l1_check.db
sqlite3 l1_check.db ".import --csv ../level1/crm_members.csv crm"

# Q1 總筆數、去重後筆數、Q2 完全重複列數
sqlite3 -header -column l1_check.db "SELECT COUNT(*) AS total_rows, (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm)) AS unique_rows, COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm)) AS dup_rows FROM crm;"

# 移除完全重複後，看 gender 分布
sqlite3 -header -column l1_check.db "SELECT gender, COUNT(*) AS cnt FROM (SELECT DISTINCT * FROM crm) GROUP BY gender ORDER BY cnt DESC;"

# 看 member_level 分布
sqlite3 -header -column l1_check.db "SELECT member_level, COUNT(*) AS cnt FROM (SELECT DISTINCT * FROM crm) GROUP BY member_level ORDER BY cnt DESC;"

# 看 city 寫法種數與分布
sqlite3 -header -column l1_check.db "SELECT COUNT(DISTINCT city) AS city_variants FROM (SELECT DISTINCT * FROM crm) WHERE TRIM(city) != '';"
sqlite3 -header -column l1_check.db "SELECT city, COUNT(*) AS cnt FROM (SELECT DISTINCT * FROM crm) GROUP BY city ORDER BY cnt DESC;"
```

:::success
![image](https://hackmd.io/_uploads/SkoKVeg-Qe.png)
![image](https://hackmd.io/_uploads/ByRKExebXx.png)
:::

- **1-2-2：用 Python 計算 9 欄空值率與 Q3～Q6**

:::spoiler 程式碼（profile_l1.py）
```python!
"""Level 1-2 資料剖析腳本：計算空值率與 Q1~Q6（不印出未遮罩個資）"""
import csv
import datetime as dt
import re

CSV_PATH = "../level1/crm_members.csv"
EXPORT_DATE = "2026-11-30"


def norm_phone(v: str):
    """STD-01：只留數字，886 開頭改 0，須為 09 + 8 碼"""
    d = re.sub(r"\D", "", v)
    if d.startswith("886"):
        d = "0" + d[3:]
    return d if re.fullmatch(r"09\d{8}", d) else None


def norm_email(v: str):
    """STD-02：去空白、小寫，須符合基本 Email 格式"""
    s = v.strip().lower()
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", s) else None


def norm_date(v: str):
    """STD-03：支援西元三種格式與民國年，並驗證日期是否存在"""
    s = v.strip()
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


def main():
    with open(CSV_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # 1. 先移除完全重複列（保留首次出現順序）
    seen, uniq = set(), []
    for r in rows:
        k = tuple(r.values())
        if k not in seen:
            seen.add(k)
            uniq.append(r)

    print(f"Q1 原始列數 = {len(rows)}")
    print(f"Q2 完全重複 = {len(rows) - len(uniq)}（移除後剩 {len(uniq)} 筆）")

    # 2. 各欄位空值數與空值率
    print("\n=== 各欄位空值率（以移除完全重複列後 188 筆為分母）===")
    for col in uniq[0].keys():
        nulls = sum(1 for r in uniq if not r[col].strip())
        print(f"{col:13s} 空值={nulls:2d}  空值率={nulls / len(uniq) * 100:4.1f}%")

    # 3. 統計 Q3 ~ Q6（只算「原本有值、但格式無效」）
    bad_email = [r["email"] for r in uniq if r["email"].strip() and not norm_email(r["email"])]
    bad_phone = [r["phone"] for r in uniq if r["phone"].strip() and not norm_phone(r["phone"])]
    bad_bday = [r["birthday"] for r in uniq if r["birthday"].strip() and not norm_date(r["birthday"])]
    fut_join = [r["join_date"] for r in uniq if (norm_date(r["join_date"]) or "") > EXPORT_DATE]

    print("\n=== Q3 ~ Q6 剖析結果 ===")
    print(f"Q3 Email 有值但無效 = {len(bad_email)}")
    print(f"Q4 手機  有值但無效 = {len(bad_phone)}")
    print(f"Q5 生日  有值但無效 = {len(bad_bday)}  範例: {bad_bday}")
    print(f"Q6 入會日晚於匯出日 = {len(fut_join)}  範例: {fut_join}")


if __name__ == "__main__":
    main()
```
:::

:::success
![image](https://hackmd.io/_uploads/rJqs2el-Xe.png)
:::

- **剖析結果彙總**

| 欄位 | 空值數 | 空值率 | 原始值樣態／問題 |
|---|---:|---:|---|
| member_id | 0 | 0.0% | 格式一致（`M` + 5 碼） |
| name | 0 | 0.0% | — |
| gender | 6 | 3.2% | 8 種寫法：F、M、female、male、1、2、女、男 |
| birthday | 9 | 4.8% | 混用 `YYYY/MM/DD`、`YYYY-M-D`、`YYYYMMDD` 與民國 `YYY/MM/DD`；有 3 筆不存在日期 |
| phone | 3 | 1.6% | 混用 `+886…`、`886-…`、`09xx xxx xxx`、`09xx-xxx-xxx`；有 2 筆格式無效 |
| email | 9 | 4.8% | 有前後空白、全大寫；有 4 筆格式無效 |
| city | 2 | 1.1% | 22 種寫法，例如台北／臺北市／Taipei／TPE、Kaohsiung／高雄 |
| join_date | 0 | 0.0% | 有 3 筆晚於匯出日（2027 年） |
| member_level | 0 | 0.0% | 中英混用：一般、銀卡、silver、金卡、GOLD |

發現的問題（附範例，已遮罩）：

1. **Email 無效（4 筆）**：缺網域（如 `r***@`）、出現兩個 `@`（如 `n***@@yahoo.com.tw`）、沒有 `@`。
2. **手機無效（2 筆）**：一筆是市話（`02-2***`），一筆位數不足（`0912***`）。
3. **生日無效（3 筆）**：`2001-13-05`（沒有 13 月）、`1990/02/30`、民國 `080/02/31`（2 月沒有 30、31 日）。
4. **入會日晚於匯出日（3 筆）**：`2027-07-15`、`2027-01-15` ×2，推測是系統時間錯誤或測試資料。

---

### 1-3 標準化與去重

| 步驟 | 規則 | 處理前筆數 | 處理後筆數 |
|---|---|---:|---:|
| 移除完全重複 | 所有欄位都相同 | 200 | 188 |
| 標準化 | 手機、Email、日期、性別、城市依 STD-01～05；會員等級統一為一般／銀卡／金卡 | — | — |
| 去除重複註冊 | 鍵值：有效手機，否則有效 Email，兩者皆無不去重；保留 `join_date` 最早者，同日取 `member_id` 較小者 | 188 | **180** |

:::spoiler 程式碼（solve_l1.py）
```python!
"""Level 1 完整練習腳本：標準化（1-3）、城市分析（1-5）並產出 answers_level1.json"""
import csv
import datetime as dt
import json
import re
import sqlite3

CSV_PATH = "../level1/crm_members.csv"
DB_PATH = "../level1/pos.db"
EXPORT_DATE = "2026-11-30"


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

    best = {}
    for r in std:
        if r["phone"]:
            k = ("phone", r["phone"])
        elif r["email"]:
            k = ("email", r["email"])
        else:
            k = ("self", r["member_id"])

        cur = best.get(k)
        if cur is None or (r["join_date"] or "9999", r["member_id"]) < (cur["join_date"] or "9999", cur["member_id"]):
            best[k] = r

    clean = sorted(best.values(), key=lambda x: x["member_id"])
    q7 = len(clean)

    with open("clean_members.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(clean[0].keys()))
        w.writeheader()
        w.writerows(clean)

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

    ans = {"Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4, "Q5": q5, "Q6": q6, "Q7": q7, "Q8": q8, "Q9": q9}
    with open("answers_level1.json", "w", encoding="utf-8") as f:
        json.dump(ans, f, ensure_ascii=False)
    print("\nanswers_level1.json =", json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
```
:::

---

### 1-4 資料字典：clean_members

| 欄位 | 中文名稱 | 型別 | 格式／值域 | 必填 | 範例 |
|---|---|---|---|:-:|---|
| member_id | 會員編號 | TEXT | `M` + 5 碼（主鍵） | ✔ | M00001 |
| name | 姓名 | TEXT | 中文姓名（個資） | ✔ | 王○明 |
| gender | 性別 | TEXT | M／F／U | ✔ | F |
| birthday | 生日 | DATE | `YYYY-MM-DD`，無效為 NULL | | 1985-03-18 |
| phone | 手機 | TEXT | `09\d{8}`，無效為 NULL（個資） | | 0912\*\*\*678 |
| email | 電子郵件 | TEXT | 小寫，符合 STD-02，無效為 NULL（個資） | | a\*\*\*@gmail.com |
| city | 城市 | TEXT | 臺北市／新北市／桃園市／臺中市／臺南市／高雄市／未知 | ✔ | 高雄市 |
| join_date | 入會日 | DATE | `YYYY-MM-DD`；晚於匯出日者保留原值，列入 1-2 剖析清單（Q6）待人工查核 | ✔ | 2023-07-07 |
| member_level | 會員等級 | TEXT | 一般／銀卡／金卡 | ✔ | 銀卡 |

---

### 1-5 分析

| 城市 | 會員數 | 營業中門市數 | 每店平均會員數 |
|---|---:|---:|---:|
| 臺北市 | 23 | 4 | 5.8 |
| 新北市 | 33 | 3 | 11.0 |
| 桃園市 | 30 | 3 | 10.0 |
| 臺中市 | 26 | 3 | 8.7 |
| 臺南市 | 25 | 2 | 12.5 |
| 高雄市 | 41 | 2 | **20.5** |
| 未知 | 2 | 0 | — |

**觀察**：高雄市每家營業中門市平均服務 20.5 位會員，是臺北市（5.8）的 3.5 倍，建議優先評估高雄展店或加強高雄門市服務量能。

---

### 答案

已將 Level 1 答案輸出為 `answers_level1.json`：

```json
{"Q1": 200, "Q2": 12, "Q3": 4, "Q4": 2, "Q5": 3, "Q6": 3, "Q7": 180, "Q8": 23, "Q9": 20.5}
```

執行 `self_check.py` 驗證結果（**9 / 9 全部正確**）：

```bash!
python3 solve_l1.py
python3 ../self_check.py answers_level1.json
```

:::success
![image](https://hackmd.io/_uploads/rkAB0xxZ7g.png)
:::

---

### 🏆 挑戰（加分題）

**用 SQL 完成剖析，並與 Python 比較**

```sql
-- 匯入：sqlite3 l1_check.db ".import --csv ../level1/crm_members.csv crm"
SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm)) AS dup_rows FROM crm;   -- 12
SELECT gender, COUNT(*) FROM (SELECT DISTINCT * FROM crm) GROUP BY gender ORDER BY 2 DESC;     -- 原始值分布
SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm) WHERE join_date > '2026-11-30';              -- 3
```

| | SQL / shell | Python |
|---|---|---|
| 優點 | 計數、分組、DISTINCT 一行完成，適合快速剖析 | 能處理複雜規則（多日期格式、日期合法性、遞移歸戶） |
| 缺點 | SQLite 無內建 regex，日期合法性難以驗證 | 程式較長 |
| 結論 | 用於剖析與交叉驗證 | 用於標準化與正式流程 |

**應在 CRM 前端加上的 3 條檢核**

1. 手機、Email 即時格式驗證（STD-01／02），不合格不可送出；註冊時以手機或 Email 查重，已存在則引導登入。
2. 生日、入會日改用日期選擇器，入會日由系統自動帶入，禁止手動輸入未來日期。
3. 性別、城市、會員等級改為下拉選單，只能選擇代碼表內的值，避免出現 22 種城市寫法。
