"""全部未通过复查的触发统计（文档 25 第 11、12 节）。"""
import csv
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("ac_review_trigger", Path(__file__).resolve().parents[1] / "scripts" / "ac_review_trigger.py")
RT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RT)

PLAN = dict(models=["a", "b", "c"], per_model=[dict(tier="main", task=t, public=True, rep=k) for t in ("AC11", "AC13", "AC14", "AC15") for k in (1, 2, 3)]
            + [dict(tier="main", task="AC51", public=False, rep=1), dict(tier="supp", task="AC11", public=True, rep=1)])


def write(runs, rows):
    runs.mkdir(parents=True, exist_ok=True)
    with open(runs / "results_ac2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["label", "task", "rep", "correct"])
        w.writeheader()
        w.writerows(rows)


def test_trigger_rules(tmp_path):
    runs = tmp_path / "main"
    rows = [dict(label=m, task="AC11", rep=k, correct=(m == "a" and k == 1)) for m in "abc" for k in (1, 2, 3)]          # 有一次通过：不触发
    rows += [dict(label=m, task="AC13", rep=k, correct=False) for m in "abc" for k in (1, 2, 3)]                          # 9 次有效、0 次通过：触发
    rows += [dict(label=m, task="AC14", rep=k, correct=False) for m in "ab" for k in (1, 2, 3)]                           # 模型 c 没有有效运行：触发，但要列出 c
    write(runs, rows)                                                                                                     # AC15 一次有效运行都没有
    for k, kind in ((1, "infra"), (2, "interrupted"), (3, "norecord")):
        d = runs / "c" / "AC14" / f"rep{k}"
        d.mkdir(parents=True)
        full = dict(task="AC14", label="c", rep=k, model="c", protocol=2, max_turns=30, max_tokens=1500000, turns=1, started="x", wall_seconds=1.0)
        if kind == "infra":
            (d / "meta.json").write_text(json.dumps(dict(full, stop_reason="error", error_kind="api")))
        if kind == "norecord":                                            # meta.json 是空对象：不完整
            (d / "meta.json").write_text("{}")
    res = {r["task"]: r for r in RT.tally(runs, PLAN, "main", True)}
    assert set(res) == {"AC11", "AC13", "AC14", "AC15"}                                                                    # 保留题和补充档不在这一组里
    assert res["AC11"]["state"] == "不触发" and res["AC11"]["passed"] == 1 and res["AC11"]["planned"] == 9
    assert res["AC13"]["state"] == "触发复查" and res["AC13"]["valid"] == 9 and res["AC13"]["models_without_valid"] == []
    assert res["AC14"]["state"] == "触发复查" and res["AC14"]["valid"] == 6 and res["AC14"]["models_without_valid"] == ["c"]
    assert len(res["AC14"]["not_valid"]["c"]) == 3 and sum("不完整" in x for x in res["AC14"]["not_valid"]["c"]) == 2
    assert res["AC15"]["state"] == "没有有效结果" and res["AC15"]["valid"] == 0                                             # 不是通过率 0%，也不触发
