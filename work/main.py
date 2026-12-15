"""一個指令從原始資料跑到最終結果：python main.py [原始資料目錄]
- 冪等：每次都從原始檔重建 out/ 下所有產出（先刪除再建立），不做增量 append
- 品質關卡：quality.py 任一「高」嚴重度規則低於門檻 → 流程中止（exit 2）並寫出原因
- 執行紀錄：每個步驟的開始時間、筆數、耗時寫入 out/pipeline.log
"""
import hashlib, json, sqlite3, subprocess, sys, time
import datetime as dt
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "out"
RAW = sys.argv[1] if len(sys.argv) > 1 else str(HERE.parent / "raw/dg_lab_student")
LOG = OUT / "pipeline.log"
OUT.mkdir(exist_ok=True)


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def rows(db, table):
    return sqlite3.connect(OUT / db).execute(f"select count(*) from {table}").fetchone()[0]


def csv_rows(name):
    return sum(1 for _ in open(OUT / name, encoding="utf-8-sig")) - 1


STEPS = [
    ("L1 會員健檢與標準化", "level1.py", lambda: f"clean_members={csv_rows('clean_members.csv')}"),
    ("L2 歸戶與全通路整合", "level2.py", lambda: f"golden_member={rows('integrated.db','golden_member')} fact_sales={rows('integrated.db','fact_sales')}"),
    ("品質關卡", "quality.py", lambda: f"rules={len(json.load(open(OUT/'scorecard.json',encoding='utf-8')))}"),
    ("L3 併購整合／事件／隱私／行銷名單", "level3.py",
     lambda: " ".join(f"{t}={rows('governed.db', t)}" for t in ("golden_member", "fact_sales", "app_events", "marketing_list", "privacy_audit"))),
]


def digest():
    """內容指紋（排除稽核表的處理時間），用來驗證冪等"""
    h = hashlib.sha256()
    for db in ("integrated.db", "governed.db"):
        con = sqlite3.connect(OUT / db)
        for (t,) in con.execute("select name from sqlite_master where type='table' order by name"):
            cols = [c[1] for c in con.execute(f"pragma table_info({t})") if c[1] != "processed_at"]
            for r in con.execute(f"select {','.join(cols)} from {t} order by {','.join(cols)}"):
                h.update(repr(r).encode())
    for f in ("clean_members.csv", "answers_level1.json", "answers_level2.json", "answers_level3.json"):
        h.update((OUT / f).read_bytes())
    return h.hexdigest()[:16]


if __name__ == "__main__":
    log(f"=== pipeline start raw={RAW}")
    t_all = time.time()
    for name, script, count in STEPS:
        t0 = time.time()
        log(f"[START] {name} ({script})")
        p = subprocess.run([sys.executable, str(HERE / script), RAW], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
        if p.returncode != 0:
            log(f"[ABORT] {name} 失敗 exit={p.returncode}\n{p.stderr.strip()}")
            sys.exit(p.returncode)
        log(f"[DONE ] {name} {count()} 耗時={time.time() - t0:.2f}s")
    log(f"=== pipeline success 總耗時={time.time() - t_all:.2f}s 內容指紋={digest()}")
