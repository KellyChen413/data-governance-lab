"""公司資料標準 v1.0（STD-01 ~ STD-06）共用函式"""
import re
import datetime as dt

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def norm_phone(v):
    """STD-01：只留數字；886 開頭改 0；須為 09 + 8 碼"""
    if v is None:
        return None
    d = re.sub(r"\D", "", str(v))
    if d.startswith("886"):
        d = "0" + d[3:]
    return d if re.fullmatch(r"09\d{8}", d) else None


def norm_email(v):
    """STD-02：去前後空白、轉小寫、格式檢查"""
    if v is None:
        return None
    e = str(v).strip().lower()
    return e if EMAIL_RE.match(e) else None


def norm_date(v):
    """STD-03：多種格式 → YYYY-MM-DD；無效回傳 None"""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    m = re.fullmatch(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", s)
        if m:
            y, mo, d = map(int, m.groups())
        else:
            m = re.fullmatch(r"(\d{2,3})[/.](\d{1,2})[/.](\d{1,2})", s)  # 民國
            if not m:
                return None
            y, mo, d = map(int, m.groups())
            y += 1911
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


def norm_gender(v):
    """STD-04"""
    s = (v or "").strip().lower()
    if s in ("m", "男", "1", "male"):
        return "M"
    if s in ("f", "女", "2", "female"):
        return "F"
    return "U"


CITY_MAP = {
    "臺北市": ["台北", "台北市", "臺北", "臺北市", "taipei", "tpe", "taipei city"],
    "新北市": ["新北", "新北市", "new taipei", "new taipei city", "ntpc"],
    "桃園市": ["桃園", "桃園市", "taoyuan", "taoyuan city"],
    "臺中市": ["台中", "台中市", "臺中", "臺中市", "taichung", "taichung city", "txg"],
    "臺南市": ["台南", "台南市", "臺南", "臺南市", "tainan", "tainan city"],
    "高雄市": ["高雄", "高雄市", "kaohsiung", "kaohsiung city", "khh"],
}
_CITY = {alias: std for std, aliases in CITY_MAP.items() for alias in aliases}


def norm_city(v):
    """STD-05"""
    s = (v or "").strip()
    if not s:
        return "未知"
    c = _CITY.get(s.lower())
    if c is None:
        raise ValueError(f"未定義的城市值：{s!r}")
    return c


def norm_member_no(v):
    """STD-06：去空白、轉大寫、去開頭 M、補零到 6 碼、加 M"""
    if v is None:
        return None
    s = re.sub(r"\s", "", str(v)).upper()
    if not s:
        return None
    if s.startswith("M"):
        s = s[1:]
    if not s.isdigit():
        return None
    return "M" + s.zfill(6)


LEVEL_MAP = {"一般": "一般", "normal": "一般", "regular": "一般",
             "銀卡": "銀卡", "silver": "銀卡", "金卡": "金卡", "gold": "金卡"}


def norm_level(v):
    s = (v or "").strip()
    return LEVEL_MAP.get(s.lower(), LEVEL_MAP.get(s))


def mask_name(n):
    if not n:
        return n
    if len(n) == 1:
        return n
    if len(n) == 2:
        return n[0] + "○"
    return n[0] + "○" * (len(n) - 2) + n[-1]


def mask_phone(p):
    return f"{p[:4]}***{p[-3:]}" if p else p


def mask_email(e):
    if not e:
        return e
    local, dom = e.split("@", 1)
    return f"{local[0]}***@{dom}"


class UnionFind:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb
