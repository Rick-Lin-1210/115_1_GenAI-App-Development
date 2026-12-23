"""離線驗證：用假的OpenAI回應跑App，不送出任何網路請求、不需要金鑰、不會產生費用。
在leftover_chef資料夾執行：python -X utf8 tests/verify_offline.py"""
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS

import httpx
import openai
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
script, sent = [], []   # script：下一次Responses要回什麼；sent：實際送出的參數


class FakeClient:
    def __init__(self, **kwargs):
        self.responses = NS(create=self.respond)
        self.embeddings = NS(create=self.embed)

    def embed(self, model, input):
        return NS(data=[NS(embedding=[1.0, 0.0]) for _ in input])

    def respond(self, **kwargs):
        sent.append(kwargs)
        item = script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def call(name, **arguments):
    item = NS(type="function_call", name=name, call_id=f"c{len(sent)}{len(script)}",
              arguments=json.dumps(arguments, ensure_ascii=False))
    return NS(status="completed", output=[item], output_text="")


def answer(status="answered", ids=("r1",)):
    text = json.dumps({"status": status, "answer": "測試回答", "source_ids": list(ids)}, ensure_ascii=False)
    return NS(status="completed", output=[], output_text=text)


def ask(responses, question="測試問題", used=0, key="test-key"):
    script[:] = responses
    sent.clear()
    os.environ["OPENAI_API_KEY"] = key
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.session_state["used"] = used
    at.text_input[0].set_value(question)
    at.button[0].click().run()
    assert not at.exception, at.exception
    return at


openai.OpenAI = FakeClient
passed = 0


def ok(name):
    global passed
    passed += 1
    print("通過｜" + name)


shop = call("make_shopping_list", recipe="番茄炒蛋", servings=3, have=["雞蛋", "鹽"])
at = ask([call("search_kitchen", query="番茄炒蛋"), shop, answer()])
record = at.session_state["record"]
assert record["stop"] == "answered" and record["requests"] == 4
assert record["shopping"]["要買"] == [{"食材": "番茄", "份量": "3顆"}, {"食材": "蔥", "份量": "2根"},
                                    {"食材": "糖", "份量": "7.5公克"}, {"食材": "油", "份量": "22.5毫升"}]
assert [x["食材"] for x in record["shopping"]["已有"]] == ["雞蛋", "鹽"]
ok("查食譜→換算清單→回答")

at.run()
assert len(sent) == 3 and at.session_state["used"] == 4
ok("畫面重跑不再送請求")

for bad in [dict(recipe="佛跳牆", servings=2, have=[]), dict(recipe="番茄炒蛋", servings=11, have=[]),
            dict(recipe="番茄炒蛋", servings=True, have=[]), dict(recipe="番茄炒蛋", servings=2, have="鹽")]:
    record = ask([call("make_shopping_list", **bad)]).session_state["record"]
    assert record["stop"] == "invalid" and record["shopping"] is None
ok("菜名、人數、型別不合格就停止，不執行工具")

record = ask([shop, answer()]).session_state["record"]
assert record["stop"] == "answered" and record["sources"]["r1"]["text"].startswith("番茄炒蛋")
ok("沒先查食譜就算清單，回答仍有食譜來源可引用")

same = lambda: call("search_kitchen", query="蛋")
record = ask([same(), same(), answer()]).session_state["record"]
assert record["steps"][1]["blocked"] == "repeated_action" and sent[-1]["tools"] == []
ok("重複動作擋下，之後不提供工具")

record = ask([call("search_kitchen", query=q) for q in "甲乙丙丁"] + [answer()]).session_state["record"]
assert record["steps"][3]["blocked"] == "tool_limit" and record["requests"] == 8
ok("查詢第4次擋下，單題最多8次請求")

assert ask([answer(ids=["r9"])]).session_state["record"]["stop"] == "invalid"
ok("引用沒查到的代號視為不合格")

at = ask([answer("insufficient", [])])
assert at.session_state["record"]["stop"] == "insufficient" and not at.session_state["record"]["steps"]
ok("範圍外：不用工具直接回insufficient")

error = openai.APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))
record = ask([error]).session_state["record"]
assert record["stop"] == "api_error" and record["requests"] == 1 and len(sent) == 1
ok("API逾時不重試，請求數照算")

for kwargs in [dict(used=33), dict(key=""), dict(question="   ")]:
    at = ask([], **kwargs)
    assert not sent and at.session_state["record"] is None
ok("超過上限、缺金鑰、空白問題：0次請求")
print(f"共{passed}項通過")
