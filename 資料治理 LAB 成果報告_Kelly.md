---
title: 資料治理 LAB 成果報告_Kelly
tags: 資料治理, LAB, 交付
---

# 資料治理 LAB 成果報告_Kelly

| 項目 | 內容 |
|---|---|
| 姓名／組員 | Kelly |
| 完成等級 | ⭐⭐⭐（含加分題） |
| 使用工具 | SSH 連線 Ubuntu 26.04.1 LTS 虛擬機 + Python 3.14.4（僅標準函式庫：csv、json、sqlite3、datetime）+ sqlite3 CLI + bash |
| 程式碼連結 | https://github.com/KellyChen413/data-governance-lab |
| self_check 結果 | Level 1：9/9　Level 2：10/10　Level 3：10/10 |

[TOC]

---

## 0. 摘要（給老闆看的 5 行）

- **有多少會員？** CRM 830 筆紀錄歸戶後為 **800 位**；併入樂活藥妝後共 **982 位**（其中 118 位兩邊都是會員）；執行 9 件刪除請求後，現有 **973 位**。
- **全通路賣多少？** 2026 上半年電商（已付款）營收 **1,532,694 元**，門市（POS）**1,992,475 元**，合計 **3,525,169 元**。
- **兩邊都買的人：** **515 位**會員在電商和門市都有消費，佔 CRM 歸戶後 800 位會員的 **64.4%**（Level 2 口徑）。
- **哪些人可以行銷？** 同時符合「同意行銷、未刪除、未退訂、6 月有活動」的共 **425 人**。
- **個資刪乾淨了嗎？** 9 件刪除請求皆已處理完成，處理後查詢各表皆為 0 筆並留有稽核紀錄；另有 2 件比對不到會員，已列入人工追蹤。

---

## ⭐ Level 1｜會員資料健檢

### 1-1 資料盤點

| 來源 | 格式 | 筆數 | 欄位 | 說明 |
|---|---|---:|---|---|
| crm_members.csv | CSV（UTF-8） | 200 | member_id, name, gender, birthday, phone, email, city, join_date, member_level | CRM 會員匯出檔（匯出日 2026-11-30），一列代表一筆註冊紀錄 |
| pos.db / stores | SQLite | 20 | store_id, store_name, city, open_date, status | 門市主檔，status 為 OPEN 或 CLOSED；city 寫法與 CRM 一樣不統一 |

### 1-2 資料剖析

先移除 **12 筆**完全重複列，剩 188 筆，以下剖析皆以這 188 筆為基礎。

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

### 1-3 標準化與去重

| 步驟 | 規則 | 處理前筆數 | 處理後筆數 |
|---|---|---:|---:|
| 移除完全重複 | 所有欄位皆相同 | 200 | 188 |
| 標準化 | 手機、Email、日期、性別、城市依 STD-01～05；會員等級統一為一般／銀卡／金卡 | — | — |
| 去除重複註冊 | 鍵值：有效手機，否則有效 Email，兩者皆無不去重；保留 join_date 最早者，同日取 member_id 較小者 | 188 | **180** |

```python
def norm_phone(v):                      # STD-01
    d = re.sub(r"\D", "", str(v))
    if d.startswith("886"): d = "0" + d[3:]
    return d if re.fullmatch(r"09\d{8}", d) else None

def norm_date(v):                       # STD-03（西元三種格式 + 民國）
    ...  # 先用 regex 拆出年月日，民國年 +1911，再交給 dt.date() 驗證日期是否存在

def key(r):                             # 去重鍵
    if r["phone"]: return ("phone", r["phone"])
    if r["email"]: return ("email", r["email"])
    return ("self", r["member_id"])     # 兩者都沒有 → 不去重
best = {}
for r in std:
    k = key(r)
    cur = best.get(k)                   # 入會日空值排最後（視為 9999）
    if cur is None or (r["join_date"] or "9999", r["member_id"]) < (cur["join_date"] or "9999", cur["member_id"]):
        best[k] = r
```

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

觀察：高雄市每家營業中門市平均服務 20.5 位會員，是臺北市的 3.5 倍，可優先評估高雄展店或補強門市服務量能。

### 答案

```json
{"Q1": 200, "Q2": 12, "Q3": 4, "Q4": 2, "Q5": 3, "Q6": 3, "Q7": 180, "Q8": 23, "Q9": 20.5}
```

### 🏆 挑戰（加分題）

**SQL 剖析對照 Python**

```sql
-- 匯入：sqlite3 l1.db ".import --csv crm_members.csv crm"
SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm)) AS dup_rows FROM crm;   -- 12
SELECT gender, COUNT(*) FROM (SELECT DISTINCT * FROM crm) GROUP BY gender ORDER BY 2 DESC;   -- 原始值分布
SELECT COUNT(*) FROM (SELECT DISTINCT * FROM crm) WHERE join_date > '2026-11-30';           -- 3
```

| | SQL / shell | Python |
|---|---|---|
| 優點 | 計數、分組、DISTINCT 一行完成，適合快速剖析 | 能處理複雜規則（多日期格式、日期合法性、遞移歸戶） |
| 缺點 | SQLite 無內建 regex，日期合法性難以驗證 | 程式較長 |
| 結論 | 用於剖析與交叉驗證 | 用於標準化與正式流程 |

**CRM 前端應加上的 3 條檢核**

1. 手機、Email 即時格式驗證（STD-01／02），不合格不可送出；註冊時以手機或 Email 查重，已存在則引導登入。
2. 生日、入會日改用日期選擇器，入會日由系統自動帶入，禁止手動輸入未來日期。
3. 性別、城市、會員等級改為下拉選單，只能選擇代碼表內的值，避免出現 22 種城市寫法。

---

## ⭐⭐ Level 2｜全通路單一會員視圖

### 2-1 會員歸戶

- 比對規則：依 STD-01、02 標準化後，有效手機或有效 Email 任一相同即視為同一人。以 Union-Find（併查集）處理遞移關係（A 與 B 同手機、B 與 C 同 Email → A、B、C 歸為同一人）。結果 830 筆紀錄歸為 **800 位** golden 會員（其中 30 個叢集由多筆紀錄合併而成）。
- 存活規則：`golden_id` 取叢集中最小的 `member_id`；姓名、城市、行銷同意等屬性取 `updated_at` 最新者；若最新紀錄的手機或 Email 為空值，則依 `updated_at` 往前取最近一筆有值者補上。
- 合併實例（遮罩）：

| golden_id | 來源紀錄 | 合併原因 |
|---|---|---|
| M000064 | M000064（蔡○明，0945\*\*\*374，r\*\*\*@hotmail.com，2024-12 更新）＋ M000811（蔡○明，0945\*\*\*374，k\*\*\*@yahoo.com.tw，2025-10 更新） | 手機相同、Email 不同，推測更換 Email 後重新註冊；屬性取 2025-10 那筆 |
| M000238 | M000238（鄭○哲，0986\*\*\*176，a\*\*\*@yahoo.com.tw，桃園市，2024-11 更新）＋ M000817（鄭○哲，0974\*\*\*322，同一 Email，臺北市，2025-11 更新） | Email 相同、手機不同，推測更換手機號碼；城市取最新的臺北市 |

### 2-2 整合資料模型

存放於 `work/out/integrated.db`：`golden_member` 800 筆、`fact_sales` 7,693 筆（電商 3,693 品項列 ＋ POS 4,000 筆）。電商買家先以有效 Email、再以有效手機比對所有 CRM 紀錄，共 **1,062 張**訂單比對到會員；未比對到者依同單 Email＋手機遞移歸戶，共 **243 位訪客**。

```mermaid
erDiagram
  golden_member ||--o{ fact_sales : "golden_id"
  golden_member {
    TEXT golden_id PK
    TEXT name
    TEXT phone
    TEXT email
    TEXT city
    TEXT updated_at
    TEXT marketing_consent
    TEXT source_ids
  }
  fact_sales {
    TEXT channel "EC / POS"
    TEXT txn_ref "訂單或交易編號"
    INT line_no
    TEXT txn_time "台北時間"
    TEXT golden_id FK "訪客或查無會員為 NULL"
    TEXT sku
    INT qty
    INT amount "qty × 單價（POS 以牌價重算）"
    TEXT status "paid / SALE / RETURN…"
    INT is_valid "是否計入營收"
  }
```

### 2-3 資料品質計分卡

| 編號 | 規則 | 面向 | 檢查筆數 | 通過 | 通過率 | 門檻 | 燈號 | 處理方式 | 主責角色 |
|---|---|---|---:|---:|---:|---:|:-:|---|---|
| DQ-01 | CRM Email 有值時須符合 STD-02 | 有效性 | 830 | 824 | 99.28% | 99.5% | 🟡 | 前端即時驗證；無效值設為 NULL 並通知會員補正 | 業務資料管家（CRM） |
| DQ-02 | CRM 生日須可解析為有效日期 | 有效性 | 830 | 797 | 96.02% | 98% | 🟡 | 改用日期選擇器 | 業務資料管家（CRM） |
| DQ-03 | 不得有同一人重複註冊（golden 數 ÷ 紀錄數） | 唯一性 | 830 | 800 | 96.39% | 95% | 🟢 | 註冊時查重；既有重複走歸戶流程 | 業務資料管家（CRM） |
| DQ-04 | 至少有一個有效聯絡方式 | 完整性 | 830 | 830 | 100% | 98% | 🟢 | 設為必填；缺漏者列入補件清單（高嚴重度品質關卡） | 資料所有者（會員營運） |
| DQ-05 | POS 金額 = 數量 × 牌價 | 準確性 | 4,000 | 3,919 | 97.97% | 97% | 🟢 | 營收一律以牌價重算；差異回報門市與財會（高嚴重度品質關卡） | 資料工程師／財會 |
| DQ-06 | POS 門市代碼須存在於門市主檔 | 一致性 | 4,000 | 3,930 | 98.25% | 97% | 🟢 | 主檔先建再開賣；無效門市交易隔離（高嚴重度品質關卡） | DBA／門市營運 |
| DQ-07 | POS 銷售（SALE）數量須大於 0 | 有效性 | 3,883 | 3,834 | 98.74% | 98% | 🟢 | POS 端直接阻擋；錯誤列不計營收（高嚴重度品質關卡） | 資料工程師 |
| DQ-08 | POS 會員編號須對應到 CRM 會員 | 一致性 | 2,416 | 2,387 | 98.80% | 98% | 🟢 | 改用掃描會員卡，取代手動輸入 | 業務資料管家（門市） |
| DQ-09 | CRM 資料在 2025-07-01～2026-06-30（報表期間結束前 12 個月）內有更新 | 及時性 | 830 | 332 | 40.0% | 80% | 🔴 | 每年寄送更新提醒；資料過舊者降低行銷優先度 | 資料所有者（會員營運） |
| DQ-10 | 電商訂單時間須帶時區 | 及時性 | 1,500 | 1,500 | 100% | 99% | 🟢 | API 規格強制使用含時區的 ISO 8601 | 資料工程師 |

燈號規則：達門檻 🟢、低於門檻 5 個百分點以內 🟡、其餘 🔴。其中 DQ-04～DQ-07 為高嚴重度規則，同時作為 3-4 自動化流程的品質關卡。

### 2-4 分析

**各通路月營收**（電商只計 paid 且不含運費；POS 排除無效門市與錯誤列並以牌價重算，RETURN 為負計入）

| 月份 | 電商 | POS | 合計 |
|---|---:|---:|---:|
| 2026-01 | 247,092 | 383,418 | 630,510 |
| 2026-02 | 232,852 | 298,505 | 531,357 |
| 2026-03 | 296,174 | 283,799 | 579,973 |
| 2026-04 | 252,960 | 316,886 | 569,846 |
| 2026-05 | 266,202 | 384,211 | 650,413 |
| 2026-06 | 237,414 | 325,656 | 563,070 |
| **合計** | **1,532,694** | **1,992,475** | **3,525,169** |

**全通路會員**：**515** 位，佔 golden 會員 **64.4** %

**消費前 10 名（遮罩）**

| 名次 | golden_id | 姓名 | 金額 |
|---:|---|---|---:|
| 1 | M000744 | 何○珊 | 13,749 |
| 2 | M000795 | 謝○宏 | 11,558 |
| 3 | M000270 | 葉○婷 | 11,360 |
| 4 | M000324 | 許○涵 | 10,955 |
| 5 | M000547 | 吳○翰 | 10,925 |
| 6 | M000448 | 羅○怡 | 10,653 |
| 7 | M000330 | 郭○軒 | 10,535 |
| 8 | M000161 | 葉○芬 | 10,417 |
| 9 | M000498 | 莊○宇 | 10,151 |
| 10 | M000402 | 蕭○傑 | 9,959 |

### 答案

```json
{"Q1": 800, "Q2": 1062, "Q3": 243, "Q4": 70, "Q5": 81, "Q6": 29, "Q7": 296174, "Q8": 1992475, "Q9": 515, "Q10": "M000744"}
```

### 🏆 挑戰（加分題）

**資料血緣圖**

```mermaid
graph LR
  A[crm_members.csv] -->|STD-01/02 標準化| B[Union-Find 歸戶]
  B --> G[(golden_member)]
  C[ec_orders.json] -->|攤平 items、轉台北時間| D[Email→手機 比對]
  G --> D
  E[pos.db: pos_transactions] -->|STD-06 會員編號| F[門市與商品檢核、牌價重算]
  P[pos.db: stores / products] --> F
  G --> F
  D --> S[(fact_sales)]
  F --> S
  S --> R[月營收／全通路會員／Top10]
  A & E & C --> Q[品質計分卡]
```

**只用手機和 Email 歸戶的風險與改進**

| 風險 | 例子 | 改進方式 |
|---|---|---|
| 錯誤合併（False Merge） | 家人共用一支手機或同一個 Email，兩人被併成一位會員 | 加上「姓名 + 生日」作為否決條件：聯絡方式相同但姓名、生日皆不同時，不自動合併，改送人工覆核 |
| 錯誤合併（號碼回收） | 電信業者把門號回收後再發給別人，新舊用戶被併在一起 | 參考 `updated_at`：兩筆紀錄相隔很久且只有手機相同時，降低信心分數 |
| 漏合併（False Split） | 換了手機又換 Email、資料打錯字 | 增加姓名 + 生日的輔助比對（見 Level 3 加分題），結果送人工覆核 |
| 遞移造成的連鎖合併 | A─B 同手機、B─C 同 Email，結果 A 與 C 其實是不同人 | 叢集超過 3 筆紀錄即自動標記覆核；保留每次合併依據，必要時可拆回 |

---

## ⭐⭐⭐ Level 3｜併購整合與隱私治理

### 3-1 併購整合

- Big5 與民國年處理方式：讀檔時以 `open(..., encoding="cp950")` 直接解碼（cp950 為 Big5 微軟擴充版，可涵蓋更多罕用字）。民國日期（生日 `065.07.14`、最後更新 `114/02/24 08:07`）拆出年份 +1911 並依 STD-03 驗證合法性，統一轉為 `YYYY-MM-DD HH:MM:00`，才能與 CRM 的 `updated_at` 直接比較。同意行銷「是／否」對應為 `Y／N`。
- 歸戶衝突處理：同叢集有 `M` 開頭編號取最小 `M`，否則取最小 `L`（樂活編號保留在 `source_ids` 便於追蹤）；行銷同意取最後更新最新那筆的值；姓名取最新那筆，手機／Email／生日取最新且有值者，城市僅 CRM 有則取自 CRM。
- 三來源歸戶結果（個資刪除前，共 982 位）：

| 類型 | 人數 |
|---|---:|
| 只有 CRM | 682 |
| CRM + 樂活 | 118 |
| 只有樂活 | 182 |

### 3-2 App 事件

| 項目 | 筆數 |
|---|---:|
| 總行數 | 25,536 |
| 壞行（隔離） | 237 |
| 重送（去重） | 474 |
| 匿名事件 | 2,449 |

處理說明：去重後共 **24,825** 筆事件（v1：6,308／v2：18,517）；壞行隔離至 `quarantine_app_events.jsonl`。v1（UTC Unix 秒）與 v2（UTC Z ISO 字串）統一為 UTC 時間做去重，統計時轉台北時間（UTC+8），事件最多為 **21 點**；使用者 ID 依 STD-06 對應 golden 會員，已刪除會員事件之會員欄設為 NULL。

**6 月漏斗**（台北時間，不含匿名與已刪除會員）

| 階段 | 會員數 | 轉換率 |
|---|---:|---:|
| view_product | 426 | — |
| add_to_cart | 314 | 73.7% |
| checkout | 203 | 64.6%（整體 47.7%） |

### 3-3 隱私治理

**稽核紀錄（遮罩）**（25 件請求中：DELETE 成功 9 件、OPT_OUT 成功 14 件、比對不到 2 件；`governed.db` 的 `privacy_audit` 僅存 `golden_id` 之 SHA-256 雜湊值，不保留可識別個資）

| request_id | 類型 | 結果 | 影響的表與筆數 | 處理時間 |
|---|---|---|---|---|
| PR001 | DELETE | DELETED | 會員 1（2 筆來源紀錄）；fact_sales 5；app_events 37 | 2026-12-14 |
| PR002 | DELETE | DELETED | 會員 1；fact_sales 6；app_events 57 | 2026-12-14 |
| PR003 | DELETE | DELETED | 會員 1；fact_sales 7；app_events 54 | 2026-12-14 |
| PR004 | DELETE | DELETED | 會員 1；fact_sales 4；app_events 56 | 2026-12-14 |
| PR005 | DELETE | DELETED | 會員 1；fact_sales 3；app_events 52 | 2026-12-14 |
| PR006 | DELETE | DELETED | 會員 1（2 筆來源紀錄）；fact_sales 2；app_events 64 | 2026-12-14 |
| PR007 | DELETE | DELETED | 會員 1；fact_sales 22；app_events 49 | 2026-12-14 |
| PR008 | DELETE | DELETED | 會員 1；fact_sales 7；app_events 33 | 2026-12-14 |
| PR009 | DELETE | DELETED | 會員 1（2 筆來源紀錄）；fact_sales 8；app_events 35 | 2026-12-14 |
| PR010～PR023 | OPT_OUT | OPTED_OUT | 從行銷名單排除（14 件） | 2026-12-14 |
| PR024 | DELETE | UNMATCHED | 0 | 2026-12-14 |
| PR025 | OPT_OUT | UNMATCHED | 0 | 2026-12-14 |

**刪乾淨的證明**

```sql
-- 處理前（記憶體中、匿名化之前）
-- golden 會員數：982
-- fact_sales 屬於 9 位刪除者的列：64
-- app_events 屬於 9 位刪除者的列：437

-- 處理後查詢（governed.db）
SELECT COUNT(*) FROM golden_member;                                   -- 973（982 − 9）
SELECT COUNT(*) FROM golden_member  WHERE golden_id IN (<9 位>);      -- 0
SELECT COUNT(*) FROM fact_sales     WHERE golden_id IN (<9 位>);      -- 0（交易保留，會員欄設為 NULL）
SELECT COUNT(*) FROM app_events     WHERE golden_id IN (<9 位>);      -- 0（事件保留，會員欄設為 NULL）
SELECT COUNT(*) FROM marketing_list WHERE golden_id IN (<9 位>);      -- 0
SELECT COUNT(*) FROM marketing_list WHERE golden_id IN (<14 位退訂>); -- 0
```

交易與事件保留但已匿名化，不影響營收與事件總量，但無法回推至個人；被刪除會員不計入 DAU、漏斗與行銷名單等任何會員層級指標。

**比對不到的請求與後續處理**：

- **PR024（DELETE，`n***@gmail.com`）**：所有 CRM 與樂活紀錄皆查無此 Email。回覆當事人「查無資料」，請其提供其他識別資訊（如手機）後重新比對，於法定期限內結案並記錄於稽核表。
- **PR025（OPT_OUT，`0900***001`）**：號碼格式有效但查無會員，疑似測試號碼。加入「全域退訂黑名單」（未來即使註冊也不會收到行銷訊息），同時確認是否為內部測試資料。

### 3-4 自動化流程

```bash
./run_pipeline.sh
```

- 執行環境與建置方式：
  - **開發與連線方式**：本機 Windows PowerShell 透過 `scp` 上傳題目檔並以 **SSH** 連線至遠端 **Ubuntu 26.04.1 LTS** 虛擬機進行開發與執行。
  - **環境建置步驟**：於虛擬機解壓 `dg_lab_student.zip` 後執行 `bash setup.sh`，自動安裝 `python3`、`sqlite3`、`jq`、`csvkit` 並建立 `~/dg_lab/`（內含 `level1`～`level3`、`self_check.py`、`work/`）。
  - **執行環境**：使用 **Python 3.14.4**（**僅使用標準函式庫**：`csv`、`json`、`sqlite3`、`datetime`、`hashlib`、`re`、`pathlib`、`subprocess`，免安裝第三方套件）搭配 `sqlite3` CLI、`jq`、`bash`。
  - **目錄與執行驗證**：原始資料置於 `~/dg_lab/level1`～`level3`（可透過參數指定），程式碼置於 `work/`，所有產出（`clean_members.csv`、`integrated.db`、`governed.db`、`answers_level*.json`、`scorecard.json`、`pipeline.log`）統一輸出至 `work/out/`。在 `work/` 執行 `./run_pipeline.sh ~/dg_lab` 後，以 `python3 ~/dg_lab/self_check.py out/answers_level{1,2,3}.json` 驗證答案。
- 冪等性如何保證：每次皆由原始檔完整重建，先刪除舊的輸出 DB 再建立，不做增量 append；排序與 ID 選取皆具確定性。最後計算所有輸出表的內容指紋（排除稽核表的處理時間欄），連跑兩次指紋皆為 `676de476e1e8fb1a`，結果完全一致。
- 品質關卡：`level1.py → level2.py → quality.py（品質關卡）→ level3.py` 依序以子程序執行。`quality.py` 中高嚴重度的 4 條規則（DQ-04～07）任一條低於門檻即以 exit 2 中止並寫入 log；設定 `DQ_STRICT=1`（門檻拉高至 99.5%）可驗證中止行為：

```text
[START] 品質關卡 (quality.py)
[ABORT] 品質關卡 失敗 exit=2
品質關卡未通過：
  DQ-05 POS 金額 = 數量 × 牌價：97.97% < 門檻 99.5%
  DQ-06 POS 門市代碼須存在於門市主檔：98.25% < 門檻 99.5%
  DQ-07 POS SALE 數量須 > 0：98.74% < 門檻 99.5%
```

- 執行 log 範例（`out/pipeline.log`）：

```text
2026-12-14 11:51:57 === pipeline start
2026-12-14 11:51:57 [START] L1 會員健檢與標準化 (level1.py)
2026-12-14 11:51:58 [DONE ] L1 會員健檢與標準化 clean_members=180 耗時=0.62s
2026-12-14 11:51:58 [START] L2 歸戶與全通路整合 (level2.py)
2026-12-14 11:51:58 [DONE ] L2 歸戶與全通路整合 golden_member=800 fact_sales=7693 耗時=0.52s
2026-12-14 11:51:58 [START] 品質關卡 (quality.py)
2026-12-14 11:51:59 [DONE ] 品質關卡 rules=10 耗時=0.23s
2026-12-14 11:51:59 [START] L3 併購整合／事件／隱私／行銷名單 (level3.py)
2026-12-14 11:52:00 [DONE ] L3 … golden_member=973 fact_sales=7693 app_events=24825 marketing_list=425 privacy_audit=25 耗時=1.39s
2026-12-14 11:52:00 === pipeline success 總耗時=2.77s 內容指紋=676de476e1e8fb1a
```

### 3-5 治理文件

**資料血緣**

```mermaid
graph LR
  CRM[crm_members.csv] --> STD[標準化 STD-01~06]
  LOHAS[lohas_members_big5.csv<br/>cp950 / 民國年] --> STD
  STD --> UF[三來源歸戶<br/>Union-Find]
  UF --> GM[(golden_member)]
  PR[privacy_requests.csv] --> PRIV[個資請求比對]
  GM --> PRIV
  PRIV -->|DELETE 移除| GM
  PRIV --> AUD[(privacy_audit)]
  EC[ec_orders.json] --> FS[(fact_sales)]
  POS[pos.db] --> DQ{品質關卡}
  DQ -->|通過| FS
  PRIV -->|匿名化| FS
  APP[app_events.jsonl] --> PARSE[解析 v1/v2]
  PARSE -->|壞行| QUA[(quarantine)]
  PARSE --> DEDUP[UTC 去重、轉台北時間]
  DEDUP --> AE[(app_events)]
  PRIV -->|匿名化| AE
  GM & FS & AE --> MKT[(marketing_list)]
  PRIV -->|OPT_OUT 排除| MKT
```

**資料目錄**

| 資料表 | 說明 | 主責角色 | 更新頻率 | 敏感等級 |
|---|---|---|---|---|
| golden_member | 三來源歸戶後的單一會員主檔（已排除刪除者） | 資料所有者（會員營運） | 每日 | 機密（含個資） |
| fact_sales | 電商 + POS 交易明細，以 golden_id 串接，含是否有效的旗標 | 資料工程師 | 每日 | 內部（可間接識別） |
| app_events | 合併兩版格式、去重後的 App 事件（台北時間） | 資料工程師 | 每小時 | 內部 |
| marketing_list | 本月可行銷名單（同意、未刪除、未退訂、近期有活動） | 業務資料管家（行銷） | 每月 | 機密 |
| privacy_audit | 個資請求處理稽核紀錄 | 法遵 | 每次請求 | 機密（稽核用） |
| quarantine_app_events | 無法解析的事件原始行 | 資料工程師 | 每次執行 | 內部 |
| scorecard | 資料品質計分卡 | 資料治理委員會 | 每日 | 內部 |

**RACI**（R 執行、A 負責、C 諮詢、I 告知）

| 工作 | 資料所有者 | 業務資料管家 | 資料工程師 | DBA | 法遵 |
|---|:-:|:-:|:-:|:-:|:-:|
| 訂定會員資料標準 | A | R | C | C | I |
| 執行歸戶與品質檢核 | I | A | R | C | I |
| 處理個資請求 | I | R | R | C | A |
| 稽核 | I | C | C | R | A |
| 系統權限與備份 | I | I | C | A／R | C |

**給老闆的一頁建議：未來 6 個月最該做的 3 件事**

1. **把「會員主檔」變成唯一真相（第 1～2 個月）**：由 CRM 和樂活共用 `golden_id`。註冊端加上格式驗證與查重（本次 830 筆 CRM 紀錄中有 30 組重複、6 筆 Email 損毀）。效益：行銷名單不重複寄送，會員數字可信。
2. **建立個資請求標準作業流程與全域退訂名單（第 1～3 個月）**：刪除請求依個人資料保護法第 13 條，收到後 **30 天內**完成（必要時可延長 30 天並以書面通知當事人），並自動產生稽核紀錄；比對不到的請求須有回覆流程。成本低、法遵風險高，應優先處理。
3. **品質關卡上線＋每週計分卡（第 3～6 個月）**：將本次流程排程化，POS 金額不符、門市代碼無效等高嚴重度問題低於門檻時自動中止並通知主責人；CRM 及時性僅 40%（🔴），需搭配會員資料更新活動。效益：營收報表不被錯誤交易污染，問題由主責角色限期修正。

### 答案

```json
{"Q1": 982, "Q2": 118, "Q3": 9, "Q4": 2, "Q5": 237, "Q6": 474, "Q7": 21, "Q8": 37, "Q9": 203, "Q10": 425}
```

### 🏆 挑戰（加分題）

**CRM Email 損毀導致未歸戶的樂活會員**

CRM 有 6 筆 Email 格式損毀（如 `s***@`，網域被截斷）。以「姓名 + 生日完全相同」比對「只有樂活」的會員，找到 **2 組候選**，且樂活 Email 前綴與 CRM 損毀 Email 一致，可信度高：

| 樂活編號 | CRM 編號 | 姓名 | CRM Email（損毀） | 樂活 Email | 判斷 |
|---|---|---|---|---|---|
| L00017 | M000385 | 李○翰 | s\*\*\*@ | s\*\*\*@yahoo.com.tw | 姓名 + 生日相同，Email 前綴相同 → 建議合併 |
| L00230 | M000681 | 洪○涵 | p\*\*\*@ | p\*\*\*@msa.hinet.net | 姓名 + 生日相同，Email 前綴相同 → 建議合併 |

做法：同名同生日機率不低，**不自動合併**，改產出「疑似重複」清單（`bonus_l3.json`）交業務資料管家人工覆核；確認後寫入人工合併對照表供流程套用，並修正 CRM Email。

**排程**：Linux 上可將 `run_pipeline.sh` 設為 cron 排程，每天 02:00 執行：

```cron
0 2 * * * cd ~/dg_lab/work && bash run_pipeline.sh >> out/cron.log 2>&1
```

---

## 心得與困難

- **精確解讀規則比寫程式更花時間**：像是完全重複列要先移除才能做剖析、訪客也要遞移歸戶、RETURN 要以負數計入營收，只要漏掉一個細節答案就會偏差，且很難從結果反推錯誤點。後來養成把每條規則先寫成一句檢核條件再對照程式的習慣，錯誤大幅減少。
- **遞移歸戶的收穫**：一開始嘗試用 SQL 自我 JOIN 找「手機或 Email 相同的人」，但遇到 A 與 B 同手機、B 與 C 同 Email 的遞移關係就卡住了；改用併查集（Union-Find）後邏輯清楚很多，也體會到實務上主資料管理需要專門的比對規則。
- **隱私治理的關鍵在於「可證明」**：原本以為 DELETE 只是把資料刪掉，實作後才發現重點是能證明已經刪乾淨——包含稽核紀錄、處理前後查詢結果、交易與事件的會員識別匿名化，而且稽核表本身不能再洩漏個資。
- **交叉審閱讓文件與程式對齊**：透過兩個 AI 工具交叉審閱程式與報告，抓出幾處「報告寫的和程式做的不一致」的落差，體會到資料治理文件與程式必須同步維護，否則在面對主管或稽核時會產生信任問題。
- **已知限制與後續改進**（不影響本次答案，`self_check` 全對）：
  - 補值排序在更新時間相同時尚未指定第二排序鍵，之後應補上會員編號作為次排序。
  - 價目表查不到的商品編號目前會使程式中止，應改為歸入異常交易並列入計分卡。
  - 個資請求類型若出現預期以外的值，應改用白名單驗證並將未知類型列入人工處理。
  - 品質關卡目前僅涵蓋 L2，應補上 L3 關卡（樂活編碼、App 壞行率、DELETE 後殘留為 0），並先寫入暫存目錄通過後再整批替換，避免中途失敗造成產出新舊混雜。
  - 稽核表的 `golden_id` 雜湊目前未加鹽，正式環境應改用 HMAC 搭配保密金鑰以防窮舉反查。
