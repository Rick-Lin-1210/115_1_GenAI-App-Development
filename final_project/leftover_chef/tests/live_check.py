"""真實API實測：用App跑questions.json每一題，會產生費用。
在leftover_chef資料夾執行：python -X utf8 tests/live_check.py --yes [次數]
結果存到live_check_record.json（含問題、步驟、回答，不含金鑰）。"""
import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
if "--yes" not in sys.argv:
    sys.exit("會呼叫真實API並產生費用；確認後加上 --yes")
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 1

records = []
for item in json.loads((ROOT / "questions.json").read_text(encoding="utf-8")):
    for n in range(1, rounds + 1):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180).run()
        at.toggle[0].set_value(True)          # 啟用真實API
        at.text_input[0].set_value(item["question"])
        next(b for b in at.button if b.label.startswith("送出")).click().run()
        assert not at.exception, at.exception
        record = at.session_state["record"]
        if record is None:
            sys.exit("沒有送出請求：" + "；".join(x.value for x in at.error))
        records.append({"情境": item["情境"], "次": n, **record})
        print(f"\n=== {item['情境']}（第{n}次）{item['question']}")
        for step in record["steps"]:
            found = [r["source_id"] for r in step.get("result", {}).get("results", [])]
            print("  工具", step["tool"], json.dumps(step["arguments"], ensure_ascii=False), found)
        print("  結束", record["stop"], "| 請求", record["requests"], "|", record["error"] or "")
        if record["answer"]:
            print("  回答", record["answer"]["answer"])
            print("  引用", [record["sources"][i]["source"] + "#" + str(record["sources"][i]["chunk_id"])
                            for i in record["answer"]["source_ids"]])
        for shopping in record["shopping"]:
            print("  清單", json.dumps(shopping, ensure_ascii=False))
        if record["stop"] == "api_error":
            sys.exit("API失敗，停止")

(ROOT / "live_check_record.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n總請求數", sum(r["requests"] for r in records))
