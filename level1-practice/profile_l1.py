"""Level 1-2 資料剖析腳本：計算空值率與 Q1~Q6（不印出未遮罩個資）"""
## 1.引入工具和常數，
# 處理驗證日期的工具簡稱為dt
# re為正規表示式(Regex)檢查字串格式
import csv
import datetime as dt
import re
# 把檔案路徑跟匯出日寫在最上方，'之後改路徑只要改這裡
CSV_PATH = "../level1/crm_members.csv"
EXPORT_DATE = "2026-11-30"

## 2.手機標準化，非數字(\D)跟空白都刪除，若開頭為國碼886切掉前三碼前面補0，整串必須剛好是 09開頭加上 8 個數字（總共 10碼），符合就回傳乾淨手機號，不符就回傳None
def norm_phone(v: str):
    """STD-01：只留數字，886 開頭改 0，須為 09 + 8 碼"""
    d = re.sub(r"\D", "", v)
    if d.startswith("886"):
        d = "0" + d[3:]
    return d if re.fullmatch(r"09\d{8}", d) else None

## 3.Email標準化
def norm_email(v: str):
    """STD-02：去空白、小寫，須符合基本 Email 格式"""
    s = v.strip().lower()
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", s) else None

## 4.日期標準化， dt.date(y, mo,d)：不用自己寫「大小月／閏年」判斷，Python會直接幫你抓出不存在的日期！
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

##5.主程式
def main():
    with open(CSV_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # 1. 先移除完全重複列（保留首次出現順序）
    seen, uniq = set(), []
    for r in rows:
        k = tuple(r.values())  ## 字典不能放進set，所以把整列的值轉成 tuple 當「指紋」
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
