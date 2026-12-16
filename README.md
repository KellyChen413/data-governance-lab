# 資料治理 LAB 成果報告_Kelly

AI 大數據班「資料治理」課程實作：會員資料健檢、全通路歸戶、併購整合與隱私治理。

- 報告：[資料治理 LAB 成果報告_Kelly.md](資料治理%20LAB%20成果報告_Kelly.md)
- 程式：`work/`
  - `common.py`：公司資料標準 STD-01～07
  - `level1.py`／`level2.py`／`level3.py`：三個等級的任務
  - `quality.py`：資料品質計分卡與品質關卡
  - `bonus_l3.py`：L3 加分（姓名＋生日輔助比對）
  - `main.py`、`run_pipeline.sh`：一鍵重跑（冪等、品質關卡不過就中止、步驟 log）
- L1 練習：`level1-practice/`（逐步筆記與 `profile_l1.py`、`solve_l1.py`，放到 `~/dg_lab/work/` 執行）
- `self_check` 結果：Level 1 **9/9**、Level 2 **10/10**、Level 3 **10/10**

---

## 開發與執行環境

| 項目 | 說明 |
|---|---|
| 本機操作端 | Windows（PowerShell，使用內建 `ssh`／`scp` 連線與傳檔） |
| 執行主機 | Ubuntu 26.04.1 LTS（GNU/Linux 7.0.0-38-generic x86_64） |
| 程式語言 | Python 3.14.4（僅使用標準函式庫：`csv`、`json`、`sqlite3`、`datetime`、`hashlib`、`re`、`pathlib`、`subprocess`，免安裝第三方套件） |
| 輔助工具 | `sqlite3`、`jq`、`csvkit`、`unzip`、`bash` |

---

## 環境建置步驟

1. **本機上傳題目壓縮檔至虛擬機**（在 Windows PowerShell 執行）：
   ```powershell
   scp "C:\Users\user\Desktop\資料治理\dg_lab_student.zip" kelly@<VM_IP>:~/
   ```
2. **SSH 連線至虛擬機並執行課程安裝腳本**：
   ```bash
   ssh kelly@<VM_IP>
   unzip ~/dg_lab_student.zip
   cd ~/dg_lab_student
   bash setup.sh
   ```
   `setup.sh` 會安裝 `python3`、`sqlite3`、`jq`、`csvkit`、`unzip`，並於 `~/dg_lab/` 建立 `level1/`、`level2/`、`level3/`、`self_check.py` 與 `work/`。

---

## 執行與驗證

```bash
# 執行完整流程（可傳入原始資料目錄，預設為 raw/dg_lab_student/）
bash work/run_pipeline.sh ~/dg_lab     # 產出在 work/out/

# 驗證三關答案
python3 ~/dg_lab/self_check.py work/out/answers_level1.json
python3 ~/dg_lab/self_check.py work/out/answers_level2.json
python3 ~/dg_lab/self_check.py work/out/answers_level3.json
```

> 原始資料與產出含模擬個資，不放進 repo（見 `.gitignore`）。
