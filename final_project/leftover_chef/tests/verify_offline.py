"""離線驗證：用假的OpenAI回應跑App，不送出任何網路請求、不需要金鑰、不會產生費用。
在leftover_chef資料夾執行：python -X utf8 tests/verify_offline.py"""
import csv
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


def answer(status="answered", ids=("r1",), can_generate=False):
    text = json.dumps({"status": status, "answer": "測試回答", "source_ids": list(ids),
                       "can_generate": can_generate}, ensure_ascii=False)
    return NS(status="completed", output=[], output_text=text)


def submit(at):
    return next(b for b in at.button if b.label.startswith("送出"))


def ask(responses, question="測試問題", used=0, key="test-key", live=True):
    script[:] = responses
    sent.clear()
    os.environ["OPENAI_API_KEY"] = key
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.session_state["used"] = used
    assert at.toggle[0].value is False   # 開關預設關閉
    at.toggle[0].set_value(live)
    at.text_input[0].set_value(question)
    submit(at).click().run()
    assert not at.exception, at.exception
    return at


openai.OpenAI = FakeClient
passed = 0


def ok(name):
    global passed
    passed += 1
    print("通過｜" + name)


shop = call("make_shopping_list", dish="", recipe="番茄炒蛋", servings=3, have=["雞蛋", "鹽"])
at = ask([call("search_kitchen", query="番茄炒蛋"), shop, answer()])
record = at.session_state["record"]
assert record["stop"] == "answered" and record["requests"] == 4
assert record["shopping"][0]["要買"] == [{"食材": "番茄", "份量": "3顆"}, {"食材": "蔥", "份量": "2根"},
                                    {"食材": "糖", "份量": "7.5公克"}, {"食材": "油", "份量": "22.5毫升"}]
assert [x["食材"] for x in record["shopping"][0]["已有"]] == ["雞蛋", "鹽"]
ok("查食譜→換算清單→回答")

at.run()
assert len(sent) == 3 and at.session_state["used"] == 4
ok("畫面重跑不再送請求")

for bad in [dict(recipe="佛跳牆", servings=2, have=[]), dict(recipe="番茄炒蛋", servings=11, have=[]),
            dict(recipe="番茄炒蛋", servings=True, have=[]), dict(recipe="番茄炒蛋", servings=2, have="鹽")]:
    record = ask([call("make_shopping_list", dish="", **bad)]).session_state["record"]
    assert record["stop"] == "invalid" and record["shopping"] == []
ok("菜名、人數、型別不合格就停止，不執行工具")

record = ask([shop, answer()]).session_state["record"]
assert record["stop"] == "answered" and record["sources"]["r1"]["text"].startswith("番茄炒蛋")
ok("沒先查食譜就算清單，回答仍有食譜來源可引用")

two = [call("make_shopping_list", dish="", recipe=n, servings=2, have=[]) for n in ("番茄炒蛋", "咖哩雞")]
record = ask(two + [answer(ids=["r1", "r2"])]).session_state["record"]
assert record["stop"] == "answered" and [x["菜名"] for x in record["shopping"]] == ["番茄炒蛋", "咖哩雞"]
ok("兩道菜產生兩張清單")

record = ask([call("make_shopping_list", dish="", recipe="高麗菜炒肉片", servings=3, have=[]), answer()]).session_state["record"]
assert {"食材": "蒜頭", "份量": "5瓣"} in record["shopping"][0]["要買"]
ok("蒜頭無條件進位成整數")

record = ask([call("make_shopping_list", dish="", recipe="咖哩雞", servings=20, have=[])]).session_state["record"]
assert record["stop"] == "invalid" and "1到10人" in record["error"] and "{" not in record["error"]
ok("超過10人顯示看得懂的訊息")

request = httpx.Request("POST", "https://example.invalid")
bad_key = openai.AuthenticationError("Incorrect API key provided: sk-proj-***WXYZ",
                                     response=httpx.Response(401, request=request), body=None)
record = ask([bad_key]).session_state["record"]
assert "金鑰無效" in record["error"] and "sk-" not in json.dumps(record, ensure_ascii=False)
ok("金鑰錯誤的訊息與紀錄不含金鑰片段")

record = ask([call("make_shopping_list", dish="麻婆豆腐", recipe="味噌豆腐湯", servings=2, have=[]),
              answer("insufficient", [])]).session_state["record"]
assert record["shopping"] == [] and record["stop"] == "insufficient"
ok("點名的菜沒收錄，不拿別的菜產生清單")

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
at = ask([], live=False)
assert not sent and at.session_state["record"] is None and at.session_state["used"] == 0
ok("未啟用真實API：按送出也是0次請求")
for dish, recipe in [("海鮮蛋炒飯", "蛋炒飯"), ("蛋炒", "蛋炒飯")]:
    record = ask([call("make_shopping_list", dish=dish, recipe=recipe, servings=2, have=[]),
                  answer("insufficient", [])]).session_state["record"]
    assert record["shopping"] == []
ok("相似或截短的菜名不產生清單")

record = ask([call("make_shopping_list", dish=" 咖哩 ", recipe="咖哩雞", servings=4, have=[]),
              answer()]).session_state["record"]
assert record["shopping"][0]["菜名"] == "咖哩雞" and record["shopping"][0]["人數"] == 4
ok("別名表：咖哩對到咖哩雞")

record = ask([call("find_recipes", have=["雞蛋", "番茄"]),
              answer(ids=["r1", "r2", "r3"])], question="我有雞蛋和番茄").session_state["record"]
matches = record["steps"][0]["result"]["matches"]
assert [m["菜名"] for m in matches] == ["番茄炒蛋", "番茄蛋花湯", "洋蔥炒蛋"]
assert matches[0]["缺少"] == ["蔥", "鹽", "糖", "油"] and record["stop"] == "answered" and record["requests"] == 2
assert all(m["text"].startswith(m["菜名"] + "（") for m in matches)
ok("手邊食材找菜：排序、缺少食材與食譜來源")

for have in (["花椰菜", "蝦子"], ["鹽", "油"]):
    record = ask([call("find_recipes", have=have), answer("insufficient", [])]).session_state["record"]
    assert record["steps"][0]["result"]["matches"] == []
ok("沒有用得上的菜（或只有調味料）回空清單")

record = ask([call("find_recipes", have=["雞蛋"]), call("find_recipes", have=["番茄"]),
              answer("insufficient", [])]).session_state["record"]
assert record["steps"][1]["blocked"] == "tool_limit" and sent[-1]["tools"] == []
ok("第2次找菜擋下")

for bad in ([], "雞蛋", [""], ["蛋"] * 21):
    assert ask([call("find_recipes", have=bad)]).session_state["record"]["stop"] == "invalid"
ok("找菜參數不合格就停止")

at = AppTest.from_file(APP, default_timeout=30).run()
sent.clear()
next(b for b in at.button if b.label == "冰箱剩食找菜").click().run()
assert at.text_input[0].value.startswith("我冰箱有雞蛋") and not sent and at.session_state["used"] == 0
ok("範例按鈕只填入文字，0次請求")

root = Path(APP).parent
with (root / "data" / "ingredients.csv").open(encoding="utf-8-sig", newline="") as file:
    rows = list(csv.DictReader(file))
paragraphs = (root / "data" / "家常食譜.txt").read_text(encoding="utf-8-sig").split("\n\n")
dishes = {row["recipe"] for row in rows}
assert len(dishes) == len(paragraphs) == 12
for paragraph in paragraphs:   # 食譜的材料和份量要和CSV一致
    name = paragraph.split("（")[0]
    listed = paragraph.split("材料：")[1].split("。")[0].split("、")
    expected = [f"{r['ingredient']}{r['amount']}{r['unit']}" for r in rows if r["recipe"] == name]
    assert [x.replace("冷藏", "") for x in listed] == expected, (name, listed, expected)
with (root / "data" / "aliases.csv").open(encoding="utf-8-sig", newline="") as file:
    assert all(row["recipe"] in dishes for row in csv.DictReader(file))
ok("12道食譜與CSV一致，別名都對得到菜")
# 雲端更新程式時不重啟：舊session裡留著改版前的6道食譜
at = AppTest.from_file(APP, default_timeout=30).run()
old = [c for c in at.session_state["library"]["chunks"] if not c["text"].startswith(("番茄蛋花湯（", "洋蔥炒蛋（"))]
at.session_state["library"] = {"chunks": old, "vectors": [[1.0, 0.0]] * len(old), "model": "m"}
script[:], os.environ["OPENAI_API_KEY"] = [call("find_recipes", have=["雞蛋", "番茄"]), answer()], "test-key"
at.toggle[0].set_value(True)
at.text_input[0].set_value("雞蛋和番茄")  # 舊session
submit(at).click().run()
assert not at.exception, at.exception[0].message
assert at.session_state["record"]["stop"] == "answered"
ok("資料更新後，舊session會改用新資料")
def generated(ok_=True, text="麻婆豆腐參考做法"):
    return NS(status="completed", output=[], output_text=json.dumps({"ok": ok_, "recipe": text}, ensure_ascii=False))


def gen_buttons(at):
    return [b for b in at.button if b.label.startswith("用AI產生")]


assert not gen_buttons(ask([answer("insufficient", [])]))
ok("範圍外不顯示產生食譜按鈕")

at = ask([answer("insufficient", [], can_generate=True)], question="麻婆豆腐怎麼做？")
assert len(sent) == 1 and len(gen_buttons(at)) == 1 and not at.session_state["record"].get("generated")
ok("沒收錄時只顯示按鈕，不自動產生")

script[:] = [generated()]
gen_buttons(at)[0].click().run()
assert not at.exception and len(sent) == 2 and "tools" not in sent[-1] and at.session_state["used"] == 2
assert at.session_state["record"]["generated"]["text"] == "麻婆豆腐參考做法" and not gen_buttons(at)
assert at.session_state["record"]["sources"] == {} and any("沒有來源" in w.value for w in at.warning)
at.run()
assert len(sent) == 2 and at.session_state["used"] == 2
ok("按下才產生1次，標示沒有來源，重跑不重送")

for kwargs in ["off", "limit"]:
    at = ask([answer("insufficient", [], can_generate=True)])
    if kwargs == "off":
        at.toggle[0].set_value(False)
    else:
        at.session_state["used"] = 40
    gen_buttons(at)[0].click().run()
    assert len(sent) == 1
ok("開關關閉或達上限時，產生食譜0次請求")

at = ask([answer("insufficient", [], can_generate=True)])
script[:] = [generated(False, "")]
gen_buttons(at)[0].click().run()
assert any("不適合" in e.value for e in at.error)
script[:] = [openai.APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))]
gen_buttons(at)[0].click().run()
assert any("逾時" in e.value for e in at.error) and at.session_state["used"] == 3
ok("拒絕產生或API失敗顯示訊息，不重試")
record = ask([call("find_recipes", have=["高麗菜"]), answer("insufficient", [], can_generate=True)],
             question="我只有花椰菜和蝦子，可以做什麼？").session_state["record"]
assert record["steps"][0]["result"] == {"matches": [], "對不上": ["高麗菜"]}
ok("模型把花椰菜換成高麗菜時，程式不採用")
print(f"共{passed}項通過")
