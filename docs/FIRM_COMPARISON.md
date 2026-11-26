# 其他 prop firm 值不值得换（2026-11-26 獨立覆核）

`onooo641-jpg/LONG-CONVEXITY` 的 `START_HERE.md` 把 **LucidFlex 50K 列為合格的第二家**，
$40,545，排在 Topstep（$37,406）前面。這份文件是用我們自己的引擎重算一遍的結果。

**結論：他的模型沒算錯，但那個排名不成立。** 三個理由，一個比一個硬。

跑法：`uv run python scripts/compare_firms.py --flips 100`

---

## 一、他自己的審計已經推翻了那個排名

同一個 repo、同一天的 `AUDIT_PRE_LIVE_20261126.md`，Addendum 1 的結論是：

> **Result: one firm qualifies — Topstep.**

而 `START_HERE.md` 仍然把 LucidFlex 寫成 "Qualifies"。**兩份文件互相矛盾，
而摘要頁是人會先看到的那一份。** 這不是他算錯，是摘要沒跟上審計。

---

## 二、那句關鍵引文來自**另一個產品**

他用來把 LucidFlex 當成「不看盤中浮虧」來建模的，是這句：

> "Unrealized gains and losses do not affect the drawdown calculation"
> （support.lucidtrading.com **16033858**）

那篇文章的標題是 **"LucidDaily Customization"**。它講的是 **LucidDaily 可以在結帳時
二選一**（EOD 或 Intraday）時，**EOD 那個選項**的說明。同一篇裡 Intraday 的說明是
"Unrealized profits and losses **are included** in the calculation"，
而且 EOD "Results in a **higher evaluation purchase price**" —— Lucid 自己為 EOD 加價。

**LucidFlex 不是 LucidDaily。** 查 LucidFlex 自己的三篇
（12945815 drawdown、12945790 evaluation、12945795 funded）：

- 確認的是「**地板怎麼移動**」：`"LucidFlex evaluation and funded accounts use an
  End-of-Day Drawdown (EOD Drawdown) system"`、`"the system calculates the account's
  highest closing balance"`
- **沒有確認**「**怎麼判違規**」：違規條款只寫 `"If your account balance reached the
  MLL, your account will be breached"`，沒說 balance 含不含浮動損益，也沒提盤中

**這兩件事是獨立的，而 Topstep 就是反例** —— 它的 MLL 同樣跟最高**收盤**餘額走，
但違規是**實時**判的（help.topstep.com 8284204）。所以「EOD 移動」推不出「EOD 判違規」。

他的審計自己也寫了：「**Until confirmed, treat them as not qualifying.**」
Addendum 2 卻把 Lucid 當成已確認來建模。

**這一條值多少**：見下表的「落差」欄，約 $11,000–13,000。

---

## 三、CrossTrade 被點名了但沒被扣掉

Lucid 沒有自己的 API，bot 要透過 **CrossTrade $49/月**才連得上。
他的腳註寫了（"≈$6.4K over 10.8 years"），但 **$40,545 那個數字沒扣**。

```
$49 x 130 個月 = $6,350
```

| | 他的表 | 扣掉 CrossTrade | 對上 Topstep $37,406 |
|---|---|---|---|
| LucidFlex（EOD 假設，他排第一） | $40,545 | **$34,195** | **輸 $3,211** |
| LucidFlex（實時假設，他自己 Add.1） | $29,037 | $22,687 | 輸 $14,719 |

**即使用他最有利的假設，把必需的平台費算進去，Topstep 還是贏。**

---

## 我們自己的引擎算出來

$900/單，2016–2026，2,185 筆，`LOCK_FIRST`，含各家跑 bot 必需的平台費：

| 產品 | 實時 P&L | closed P&L | 落差 | 帳戶數 | XFA |
|---|---|---|---|---|---|
| **Topstep 50K No-Activation** | **$34,668** | $48,363 | $13,695 | 203 | 53 |
| Topstep 50K Standard | $34,079 | $45,933 | $11,854 | 203 | 53 |
| LucidFlex 50K DLL on | $33,769 | $45,184 | $11,416 | 200 | 52 |
| DayTraders EOD 50K | $28,869 | $41,387 | $12,518 | 200 | 52 |
| LucidFlex 50K DLL off | $26,769 | $39,759 | $12,991 | 200 | 52 |

**同一個假設下，Topstep 兩種讀法都贏。**

把 CrossTrade 拿掉（＝他的算法），我們的引擎給 LucidFlex **$40,188**，
對上他的 $40,545 —— **差 0.9%**。所以他的模型是對的，差別純粹是那筆費用。

### 掷硬幣基準才是真正分勝負的地方

同樣的交易、同樣的規則、**方向隨機**，100 次：

| 產品 | 擲硬幣中位 | 為正 | 策略贏過 |
|---|---|---|---|
| **Topstep No-Activation** | **$6,780** | 73% | 100% |
| Topstep Standard | $5,474 | 64% | 99% |
| **LucidFlex DLL on** | **$518** | 53% | 100% |
| DayTraders EOD | −$4,266 | 40% | 100% |
| LucidFlex DLL off | −$9,576 | 19% | 100% |

這一欄量的是「**完全沒有優勢的人，光靠這家的規則能拿到多少**」。

- **Topstep 的結構本身付 $6,780。**
- **LucidFlex 的結構本身只付 $518。**

所以 LucidFlex 的淨利幾乎**全部**來自方向判斷，Topstep 有約 $6,800 來自規則。
這跟「LucidFlex 毛利較高」給人的印象是相反的：
**LucidFlex 是萬一優勢是雜訊時，摔得最重的那一家。**

這門生意的立論從頭到尾就是「結構的不對稱」，而 LucidFlex 把那層買掉了
（一次性收費 ＋ 平台月費，剛好吃掉結構給的那一塊）。

---

## 所以

**留在 Topstep。** 不是因為別家不好，是因為：

1. 他自己的審計也是這個結論，只有摘要頁沒跟上
2. 讓 LucidFlex 領先的那條規則，引文出自另一個產品
3. 加回跑 bot 必需的平台費，領先就沒了
4. 就算領先，那個領先也**不含任何結構紅利** —— 它把這門生意唯一不靠運氣的部分換掉了

### 要推翻這個結論，需要什麼

只有一件事：**Lucid 白紙黑字說 LucidFlex 的違規判斷不看盤中浮動損益。**
那值約 $11,400。寫信問 support 比讀頁面快，而且問題要這樣問：

> On a LucidFlex 50K account, if an open position's floating loss touches the
> Max Loss Limit during the session but the trade closes back above it, is the
> account breached?

拿到書面答覆再回來重跑 `scripts/compare_firms.py`。**在那之前，Lucid 的數字
只能當上界讀。**

### 已經排除的

馬來西亞受限：MyFundedFutures、Tradeify、FundedNext、Alpha Futures、
Blue Guardian、FuturesElite。
禁全自動：Take Profit Trader、Elite Trader Funding、FXIFY、Earn2Trade、
Alpha Futures、Blue Guardian、Top One、Phidias、The5ers 等。
名單出處是 fork 的 `docs/radar/prop_firms.csv`（46 家），**沒有獨立覆核過**，
要換家之前自己再確認一次該家的 bot 政策和馬來西亞資格。
