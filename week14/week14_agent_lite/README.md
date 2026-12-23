# 第14週精簡版｜有上限的官方文件Agent

模型每一輪自己選：搜尋、閱讀，或回答。每一輪四步：①問模型 ②A檢查 ③執行工具 ④結果交回模型。最多4輪、搜尋最多2次。

- [學生Notebook](../生成式AI應用開發_第14週_Agent基礎與工作流程_精簡版_學生版.ipynb)／[閱讀版](../生成式AI應用開發_第14週_Agent基礎與工作流程_精簡版_學生版.md)
- [教師導讀](../第14週_精簡版_教師導讀.md)、[B紀錄表](B紀錄表.md)
- 學生起點：[student/app.py](student/app.py)；教師完整範例：[teacher/app.py](teacher/app.py)

## 1 建立環境與啟動

在VS Code開啟`week14/week14_agent_lite`，於該資料夾的PowerShell執行：

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run student/app.py
```

套件版本和第13週修訂版相同，另加httpx與beautifulsoup4。教師啟動改成`python -m streamlit run teacher/app.py`。

## 2 完成A

唯一的程式練習是`stop_reason(search_count, max_searches, tool_name, is_repeat)`。把Notebook第5節完成的函式貼到`student/app.py`的同名位置，存檔後重新執行。

| 情況 | 回傳 |
|---|---|
| 這次是搜尋，而且已搜尋次數≥上限 | `"search_limit"` |
| 否則，這次和之前執行過的動作完全相同 | `"repeated_action"` |
| 其他 | `None`（可以執行） |

A未完成或判斷錯誤時，不會送出任何請求。

## 3 設定金鑰與操作

把[.env.example](.env.example)複製成本資料夾的`.env`，填入自己的金鑰；Notebook第8節也讀同一份。不要提交或分享真實檔案。
部署到Streamlit Cloud時，在平台Secrets填同樣兩個名稱（格式見`student/.streamlit/secrets.example.toml`）。

1. 預設離線：按「執行」只跑A的8筆檢查，0次API。
2. 勾「啟用真實API」，輸入問題，按一次「執行」；一題最多6次Responses，不要連按。
3. 看結束原因、步驟表格與答案；按引用按鈕打開原文。
4. 下載`agent_record.json`，回Notebook第9-1節讀回，再填[B紀錄表](B紀錄表.md)。

建議正常題：「在Streamlit表單裡，修改輸入值和按下提交按鈕，分別何時讓程式重新執行？請找官方依據。」
建議不足題：「Streamlit官方文件有沒有公布2.0版的確定發布日期？」

## 4 紀錄的7個欄位

| 欄位 | 記什麼 |
|---|---|
| question、model | 問題與模型名稱 |
| steps | 每一步：第幾輪、哪個工具、參數，以及結果（或被擋下的原因） |
| pages | 搜尋登記的頁面：網址與讀到的原文（還沒讀就是null） |
| answer | 最後答案：status、answer、source_ids；沒有合格答案就是null |
| stop | 結束原因 |
| api_calls | 這題總共送了幾次Responses |

## 5 限制

- 搜尋只在docs.python.org、www.python.org、docs.streamlit.io；不是官方網域的網址不會登記。
- 閱讀不跟轉址、不執行JavaScript，只留本文前3000字元；讀不到不等於官方沒有寫。
- 不自動重試（`max_retries=0`）、`timeout=60`、`store=False`。
- 程式只檢查格式與引用，答案內容要靠B打開原文核對。
