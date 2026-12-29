# 剩食料理小幫手（Agent＋RAG）

租屋自己開伙的學生，用一般說法問「手邊的食材能做什麼、能放多久、還要買什麼」。App查食譜與保存手冊後回答並附原文；需要時依人數換算出採買清單。

- 雲端網址：https://1151genai-app-development-ctgdbju5tzsl4kntvyylpn.streamlit.app/
- 第6組：a113221009 陳昱翔、a113221055 徐宇宸、a113221073 林劭叡
- 規格：[SPEC.md](SPEC.md)｜驗收：[期末驗收表.md](期末驗收表.md)｜AI使用說明：[AI使用紀錄.md](AI使用紀錄.md)
- 起點：第11週修訂版App的檢索函式＋第14週精簡版App的Agent迴圈

> 資料是教學示範內容，不是食品安全或醫療的權威建議。不確定能不能吃就丟掉。

## 1 功能

| 功能 | 例子 | App會怎麼做 |
|---|---|---|
| 剩食找菜 | 我有雞蛋和番茄，可以做什麼？ | 程式比對CSV，列出最多3道菜與缺少的食材，附食譜原文 |
| 別名 | 4個人煮咖哩要買什麼？ | 「咖哩」依別名表當成咖哩雞 |
| 參考食譜 | 麻婆豆腐怎麼做？ | 先說沒有收錄；按按鈕才由AI產生，標示沒有來源 |
| 相似菜名 | 海鮮蛋炒飯要買什麼？ | 不當成蛋炒飯，說明沒有收錄 |
| 查食譜 | 番茄炒蛋怎麼做？ | 查1次，回答步驟並附食譜原文 |
| 多步驟 | 我有隔夜飯和雞蛋，可以做什麼？剩飯能放幾天？ | 分別查食譜和保存手冊 |
| 採買清單 | 3個人吃番茄炒蛋，家裡有雞蛋和鹽，要買什麼？ | 程式換算份量、扣掉已有食材，附食譜原文 |
| 保存安全 | 放室溫一整晚的咖哩還能吃嗎？ | 依保存手冊回答 |
| 資料沒有答案 | 佛跳牆要燉多久？ | 回答資料不足，不編做法 |
| 兩道菜 | 番茄炒蛋和咖哩雞要買什麼？ | 各產生一張清單（每題最多3張） |
| 沒收錄的菜 | 麻婆豆腐要買什麼？ | 說明沒有收錄，不拿相近的菜代替 |
| 與料理無關 | 幫我訂高鐵票 | 不查資料，直接說明無法回答 |

## 2 架構

```text
問題 ─► ① Responses（附三個工具的說明書）
          │  模型提出工具？
          ├─ 是 ─► ② check_call（參數）＋ stop_reason（次數上限、重複）
          │          ├─ 擋下 ─► 交回「已擋下」，之後只能回答
          │          └─ 放行 ─► ③ search_kitchen：embed_texts → rank_chunks → 登記r1、r2…
          │                       或 find_recipes：手邊食材比對CSV → 排序 → 最多3道
          │                       或 make_shopping_list：比對菜名與別名 → 換算人數 → 扣掉已有
          │        ④ 工具結果交回 ─► 回到①
          └─ 否 ─► check_answer（格式、只引用查到的代號）─► 畫面
```

RAG是`search_kitchen`（`app.py`第1、2節）；Agent是決定用哪個工具、查幾次的迴圈（第3節）。找菜排序與份量換算是一般程式碼，不是模型算的。

| 檔案 | 內容 |
|---|---|
| `app.py` | 1 RAG函式｜2 三個工具｜3 迴圈與檢查｜4、5 畫面 |
| `data/家常食譜.txt` | 12道食譜，一道一段 |
| `data/aliases.csv` | 菜名別名表 |
| `data/食材保存手冊.txt` | 冷藏與保存規則 |
| `data/ingredients.csv` | 每道菜的食材與份量 |
| `questions.json` | 驗收題 |
| `tests/verify_offline.py` | 離線驗證 |

## 3 使用方式

### 本機執行

```powershell
cd final_project/leftover_chef
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

在`.env`填入自己的`OPENAI_API_KEY`。開啟網頁後要先打開「啟用真實API」開關（預設關閉），按送出才會呼叫API。

### 部署到Streamlit Community Cloud

1. 把本資料夾推上GitHub（確認沒有`.env`）。
2. 在Streamlit Community Cloud建立App，Main file path填`final_project/leftover_chef/app.py`（依你的Repo結構調整）。
3. 在Secrets照`.streamlit/secrets.example.toml`填寫。
4. 用沒登入的瀏覽器視窗開網址，打開「啟用真實API」問一題，再把網址填到本頁上方。

畫面上的三個範例按鈕只會把問題填進輸入框，按「送出」才呼叫API。

### 離線驗證（不需金鑰、不產生費用）

```powershell
.\.venv\Scripts\python.exe -X utf8 tests/verify_offline.py
```

真實API實測（會產生費用，9題各跑2次約46次請求）：

```powershell
.\.venv\Scripts\python.exe -X utf8 tests/live_check.py --yes 2
```

## 4 成本估算

每題1～8次請求（最多3次Embedding＋5次Responses）；每個session最多40次請求。

單價（2026-12-23查詢）：[gpt-5.4-mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)每百萬token輸入US$0.75、快取輸入US$0.075、輸出US$4.50；[text-embedding-3-small](https://developers.openai.com/api/docs/models/text-embedding-3-small)每百萬token US$0.02。

以下是加入找菜工具前的舊版實測，改版後尚未重測；工具說明和食譜變多，實際費用可能略高。

實測（2026-12-23，驗收題9題各跑1次、共23次請求，token數取自API回傳的usage）：

| 項目 | token | 費用 |
|---|---:|---:|
| Responses輸入（未快取） | 15,296 | US$0.0115 |
| Responses輸入（快取） | 8,704 | US$0.0007 |
| Responses輸出 | 1,224 | US$0.0055 |
| Embedding | 7,246 | US$0.0001 |
| **合計（9題）** | | **約US$0.018** |

平均每題約US$0.002；完全沒有快取時約US$0.003。全組300次請求遠低於US$1。實際以後台帳單為準。

## 5 限制

- 只收錄12道菜；沒收錄的菜會回資料不足。
- 「AI參考食譜」是模型自己寫的，沒有來源也沒有查證，做法、份量、過敏原可能有錯。
- 找菜只比對食材名稱，不比數量，也不判斷食材是否新鮮；鹽、糖、油、醬油只對得上調味料的菜不推薦。
- 別名只認`data/aliases.csv`列出的；模型若自己改寫使用者的菜名，程式擋不到。
- 採買清單支援1到10人，每題最多3道菜。
- 採買清單的「已有」只比對名稱，不比數量。
- 保存天數是示範用的保守數字，不代表官方標準。
- 相似度門檻0.2不一定擋得掉不相關段落，靠模型規則回insufficient。
- 「啟用真實API」開關只是避免誤送，任何訪客都能打開，不是存取控制。
- 請求上限以session計算，重新整理就重算；要在OpenAI後台另設用量上限。
- 程式只檢查引用代號是否真的查到過，不檢查回答內容是否正確。
