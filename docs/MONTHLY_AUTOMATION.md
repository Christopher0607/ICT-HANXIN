# 每月自動更新

每月 **1 號 03:20 UTC**（馬來西亞 11:20）自己跑，把新的一個月接到前瞻記錄上。
`.github/workflows/monthly.yml`。

**這件事不需要任何模型。** 抓 K 棒、合併、算訊號、追加記錄全都是確定性的腳本 ——
一個需要判斷的步驟，就是一個沒人看的時候會安靜壞掉的步驟。
選用的講評在另一個檔案裡，而且碰不到任何數字。

---

## 設定（只有一件事是必要的）

GitHub → 這個 repo → **Settings → Secrets and variables → Actions**
→ **New repository secret**

| Secret | 必要？ | 用途 |
|---|---|---|
| **`DATABENTO_API_KEY`** | **是** | 抓新的 1 分鐘 K 棒。沒有它這個 job 還是會跑，但只能重新檢查已有的資料，並且在 log 上印一行警告 |
| `ANTHROPIC_API_KEY` | 否 | 月度講評，優先用 |
| `DEEPSEEK_API_KEY` | 否 | 上面那個沒有、出錯、或**額度用完**的時候接手 |

**key 只能放在這裡。** 不要寫進 workflow、不要寫進任何檔案、不要貼進對話 ——
GitHub 的 secret 在 log 裡會自動遮蔽，貼在別處的不會。

模型名稱會改。兩個都是環境變數，所以改名是設定問題不是改程式：
`MONTHLY_ANTHROPIC_MODEL`（預設 `claude-sonnet-5-5`）、
`MONTHLY_DEEPSEEK_MODEL`（預設 `deepseek-reasoner`）。
呼叫回 model-not-found 就是該換名字了。

---

## 它做什麼

| 步驟 | 失敗了會怎樣 |
|---|---|
| 1. 抓 `上次資料結束前 3 天` → `今天`（不含） | job 失敗，什麼都不 commit |
| 2. `ingest.py` 合併並校驗 | 同上 |
| 3. `forward_log.py` **追加**新交易 | 同上 |
| 4. `pytest` | 同上 |
| 5. 寫 `docs/monthly_latest.txt` | —— |
| 6. 講評（選用） | **不影響 job**，寫一句「這個月沒有講評」就過 |
| 7. commit + push | 沒有變化就不 commit |

**為什麼往回抓 3 天**：重疊的那幾天是 `fetch_databento.py` 用來自我驗證的 ——
逐棒比對已有資料，不一致就 raise。參數如果重現不出原始序列
（時間戳約定改了、換了連續合約、bar 被修訂），後面拿新資料算的每件事都不可信，
而事後才發現比多付三天的錢貴得多。

**費用**：最近三次月度拉取分別報價 $0.0457、$0.0801、$0.1209。
超過 $1.00 會在下載前中止。

---

## 講評為什麼碰不到數字

`scripts/monthly_summary.py` 只讀 `docs/monthly_latest.txt`，只寫
`docs/monthly_commentary.md`。它不碰 `docs/forward_log.csv`，不碰 `data/`。

理由不是潔癖：**一份模型能影響內容的前瞻記錄，就不是前瞻記錄了。**
這份記錄的全部價值在於它只追加、沒被重算過、參數沒有因為結果而動過。
一個會看著數字寫東西的步驟，如果同時也能改數字，那條保證就沒了。

它的 prompt 裡寫死了三件事，而且有測試盯著（`tests/test_monthly.py`）：

- 這個樣本數下幾乎任何一個月都落在雜訊裡
- 好月份不是確認，壞月份不是壞掉
- **不准建議改參數、改風險、改策略**

兩個 key 都沒有的時候，它照樣寫檔，內容就是那份數字報告本身。
**那是正常狀態，不是錯誤。**

---

## 手動跑

```bash
# 完整一輪，和排程跑的一模一樣
DATABENTO_API_KEY=... uv run --extra data python scripts/monthly_update.py

# 不連線，只重新檢查已有資料
uv run python scripts/monthly_update.py --skip-fetch

# 講評（沒 key 就只印數字）
uv run python scripts/monthly_summary.py
```

GitHub 上也可以手動觸發：Actions → monthly update → **Run workflow**。

---

## 出事了怎麼看

跑完 Actions 頁面的 **Summary** 會直接貼出 `monthly_latest.txt`，
每一步是 `[ok ]` 還是 `[FAIL]` 一眼看得到。

| 症狀 | 多半是 |
|---|---|
| `DATABENTO_API_KEY not set` 警告 | secret 沒設，或名字打錯 |
| `dataset_unavailable_range` | 撞到訂閱上限，把 `--end` 往前挪一天 |
| overlap 比對 raise | **不要繞過**。供應商對同一批 bar 給了不同答案，先查清楚 |
| `ingest.py` 的 max abs diff 不是 0 | **不要繞過**。指標歷史會被改寫 |
| `forward_log.csv` 出現 `-` 行 | 最嚴重的一種。那不該發生，記錄只能追加 |
