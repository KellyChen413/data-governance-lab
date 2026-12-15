# 好日子集團資料治理 LAB

AI 大數據班「資料治理」課程實作：會員資料健檢、全通路歸戶、併購整合與隱私治理。

- 報告：[HackMD_報告.md](HackMD_報告.md)
- 程式：`work/`
  - `common.py`：公司資料標準 STD-01～07
  - `level1.py`／`level2.py`／`level3.py`：三個等級的任務
  - `quality.py`：資料品質計分卡與品質關卡
  - `bonus_l3.py`：L3 加分（姓名＋生日輔助比對）
  - `main.py`、`run_pipeline.sh`：一鍵重跑（冪等、品質關卡不過就中止、步驟 log）

## 執行

```bash
# 先把講師提供的 dg_lab_student 放到 raw/dg_lab_student/
bash work/run_pipeline.sh        # 產出在 work/out/
```

self_check：L1 9/9、L2 10/10、L3 10/10。

> 原始資料與產出含模擬個資，不放進 repo（見 .gitignore）。
