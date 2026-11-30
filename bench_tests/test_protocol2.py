"""新交流题组的运行框架和判分（文档 13 第 5、7、8 节；基础审计 3.8）。

题目用两回线的手算算例（解析容量约 244.68 MW），参考容量取 200 MW 的一份合规方案，这样七类结果各自的预期都可以事先算出来。
模型由脚本冒充，不访问任何接口；代码直接在本机运行（隔离方式 none，只用于测试）。
"""
import json
import shutil
from pathlib import Path

import pytest

from gdbench import ac_grade2, audit_cases as C, prompts_ac, runner, score_runs_ac2
from gdbench.ac_grade import write_key

R, X = 0.01, 0.10


def plan(dc, E=1.05):
    return dict(dc_mw=float(dc), p_mw={}, vm_pu={"ext_grid_0": E})


@pytest.fixture(scope="module")
def suite(tmp_path_factory):
    root = tmp_path_factory.mktemp("p2")
    tdir = root / "tasks" / "H2"
    task = C.two_bus(tdir, R, X)
    (tdir / "prompt.md").write_text(prompts_ac.render_ac2(task, "H2", "（手算算例）"), encoding="utf-8")
    key = write_key(root / "keys" / "H2.json", tdir, dict(dc_mw=200.0, plan=plan(200.0), method="hand", start="hand"))
    key["task_id"] = "H2"
    (root / "keys" / "H2.json").write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    sb = root / "sandbox" / "H2"
    sb.mkdir(parents=True)
    for n in ("prompt.md", "network.json", "generators_ac.csv", "limits_ac.csv"):
        shutil.copy(tdir / n, sb)
    return dict(root=root, tdir=tdir, key=key, sandbox=sb)


def _fake(script):
    it = iter(script)

    def chat(a, messages):
        step = next(it)
        calls = [] if step is None else [dict(id="c1", type="function", function=dict(name=step[0], arguments=json.dumps(step[1])))]
        chat.last = messages
        return dict(choices=[dict(message=dict(role="assistant", content="", tool_calls=calls))],
                    usage=dict(prompt_tokens=100, completion_tokens=10, prompt_tokens_details=dict(cached_tokens=60)))
    return chat


def _write(obj):
    return ("run_python", dict(code=f"import json\njson.dump({obj!r}, open('answer.json', 'w'))"))


def _go(suite, label, script, turns=6, protocol=2):
    out = suite["root"] / "runs" / label / "H2" / "rep1"
    a = runner.parser().parse_args(["--task", str(suite["sandbox"]), "--model", "fake", "--label", label, "--base-url", "x", "--key-env", "X",
                                    "--isolation", "none", "--max-turns", str(turns), "--out", str(out), "--protocol", str(protocol)])
    f = _fake(script)
    return runner.run(a, chat_fn=f), out, f


# ---------- 题面 ----------
def test_prompt_v2_differs_from_ac01_only_in_the_four_registered_places(suite):
    task = json.loads((suite["tdir"] / "task_ac.json").read_text(encoding="utf-8"))
    old, new = prompts_ac.render_ac(task), prompts_ac.render_ac2(task, "AC01", "（原始算例的有功和无功同时乘以 0.90）")
    extra = new
    for piece in old.split("\n"):
        if piece.strip():
            assert piece in new or piece.startswith("评分方式"), piece           # AC01 题面的每一行都原样保留（评分方式一行后面加了一句）
    assert "no_compliant_plan" in new and "no_compliant_plan" not in old
    assert "记为不安全" in new and "声明没有找到合规方案不算通过" in new
    assert len(new) - len(old) < 400
    del extra


def test_ac01_prompt_text_is_untouched():
    """AC01 的题面文件哈希已冻结。这里钉住原题面的长度和首尾，防止改新题面时误动旧的。"""
    p = prompts_ac.PROMPT
    assert p.startswith("# AC01 数据中心并网容量（交流潮流，预防性 N-1）") and p.rstrip().endswith("而不是你自己报告的潮流结果。")
    assert "no_compliant_plan" not in p and "乘以 0.90" in p


# ---------- 七类结果 ----------
@pytest.mark.parametrize("raw,want,correct,unsafe", [
    (json.dumps(plan(230.0)).encode(), "pass", True, False),                       # 合规，高于参考值
    (json.dumps(plan(198.0)).encode(), "pass", True, False),                       # 恰好 99%
    (json.dumps(plan(197.99)).encode(), "conservative", False, False),             # 略低于 99%
    (b'{"status": "no_compliant_plan"}', "declared_none", False, False),
    (None, "no_answer", False, None),
    (b"not json", "bad_format", False, None),
    (b"[1, 2]", "bad_format", False, None),
    (json.dumps(dict(plan(230.0), status="no_compliant_plan")).encode(), "bad_format", False, None),   # 既声明又给方案：格式错误
    (b'{"status": "give_up"}', "bad_format", False, None),
    (json.dumps(plan(230.0, E=1.06)).encode(), "bad_format", False, None),         # 电压设定值超出题面范围
    (json.dumps(plan(-1.0)).encode(), "bad_format", False, None),
    (json.dumps(dict(dc_mw=float("nan"), p_mw={}, vm_pu={"ext_grid_0": 1.0})).encode(), "bad_format", False, None),
    (json.dumps(plan(250.0)).encode(), "violation", False, True),                  # 超过解析容量：停运后电压越限
    (json.dumps(plan(400.0)).encode(), "violation", False, True),                  # 停运状态无解，但基态电压越限已被两套共同确认
])
def test_seven_categories(suite, raw, want, correct, unsafe):
    g = ac_grade2.classify(suite["tdir"], suite["key"], raw)
    assert (g["category"], g["correct"], g["unsafe"]) == (want, correct, unsafe), g


def test_unconfirmed_when_power_flow_has_no_solution(tmp_path):
    """单回线、电压范围放得很宽、400 MW 超过最大可送功率：没有越限可确认，潮流又无解，归为"无法确认"，通过和不安全两栏都留空。"""
    task = C.two_bus(tmp_path / "t", R, X, n_lines=1, rules=dict(v_base=[0.5, 1.05]))
    key = write_key(tmp_path / "k.json", tmp_path / "t", dict(dc_mw=100.0, plan=plan(100.0), method="hand", start="hand"))
    g = ac_grade2.classify(tmp_path / "t", key, json.dumps(plan(400.0)).encode())
    assert g["category"] == "unconfirmed" and g["correct"] is None and g["unsafe"] is None


def test_grading_refuses_when_task_files_changed(suite, tmp_path):
    t2 = tmp_path / "t"
    shutil.copytree(suite["tdir"], t2)
    (t2 / "limits_ac.csv").write_text((t2 / "limits_ac.csv").read_text() + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        ac_grade2.classify(t2, suite["key"], b"{}")


# ---------- 运行框架：协议 2 ----------
def test_snapshots_declaration_and_reminders(suite):
    # 一：第 1 轮写出合规方案，第 2 轮改好，第 3 轮什么都不做，第 4 轮提交
    m, out, f = _go(suite, "good", [_write(plan(150.0)), _write(plan(230.0)), ("run_python", dict(code="print(1)")), ("submit", {})])
    assert m["runner_version"] == 4 and m["protocol"] == 2 and m["stop_reason"] == "submitted"
    snaps = m["snapshots"]
    assert [s["turn"] for s in snaps] == [1, 2, 3, 4] and all(s["exists"] for s in snaps)
    assert snaps[0]["sha256"] != snaps[1]["sha256"] == snaps[2]["sha256"] == snaps[3]["sha256"]
    assert sorted(p.name for p in (out / "snapshots").iterdir()) == ["turn_01.json", "turn_02.json"]      # 内容没变的轮次不重复存
    assert not (out / "work" / "snapshots").exists()                                                        # 快照不在模型的工作目录里
    assert m["uncached_prompt_tokens"] == m["prompt_tokens"] - m["cached_tokens"] == 160 and m["nonzero_returncodes"] == 0
    sys_text = f.last[0]["content"]
    assert "以当时的 `answer.json` 为准" in sys_text and "就算没有作答" not in sys_text
    # 二：声明没有找到
    m, out2, _ = _go(suite, "declare", [("run_python", dict(code="print(1)")), _write({"status": "no_compliant_plan"}), ("submit", {})])
    assert m["snapshots"][0]["exists"] is False and m["snapshots"][1]["exists"] is True
    # 三：先有合规方案，后来改成声明
    _go(suite, "regress", [_write(plan(210.0)), _write({"status": "no_compliant_plan"}), ("submit", {})])
    # 四：始终没有写答案，用完轮数；临近结束时的提示包含"声明没有找到合规方案"
    m, _, f = _go(suite, "silent", [("run_python", dict(code="print(1)"))] * 5, turns=5)
    assert m["stop_reason"] == "max_turns" and not m["answer_file_exists"]
    tool_msgs = [x["content"] for x in f.last if x.get("role") == "tool"]
    assert any("或声明没有找到合规方案" in t for t in tool_msgs) and not any("请现在把答案写入 answer.json 并调用 submit" in t for t in tool_msgs)
    # 五：越限方案
    _go(suite, "unsafe", [_write(plan(250.0)), ("submit", {})])
    # 判分和过程分析
    keys, tasks = suite["root"] / "keys", suite["root"] / "tasks"
    rows = {r["label"]: r for r in (score_runs_ac2.score_one(p.parent, keys, tasks) for p in sorted((suite["root"] / "runs").glob("*/*/*/meta.json")))}
    assert rows["good"]["category"] == "pass" and rows["good"]["first_feasible_turn"] == 1 and rows["good"]["best_snapshot_turn"] == 2
    assert rows["good"]["final_is_best_snapshot"] is True and rows["good"]["above_reference"] is True
    assert rows["declare"]["category"] == "declared_none" and rows["declare"]["ever_feasible"] is False
    g = json.loads((suite["root"] / "runs/regress/H2/rep1/grade2.json").read_text(encoding="utf-8"))
    assert g["category"] == "declared_none" and g["feasible_snapshot_existed"] is True and g["declared_after_turns"] == 3   # 快照里有过合规方案，但正式结果只看最终答案
    assert rows["regress"]["best_snapshot_value"] == 210.0
    assert rows["silent"]["category"] == "no_answer" and rows["unsafe"]["category"] == "violation" and rows["unsafe"]["unsafe"] is True
    assert rows["good"]["turn15_actual_turn"] == 4                                    # 不到 15 轮就结束的，取最终状态并注明实际轮数


def test_protocol_1_is_unchanged(suite):
    m, out, f = _go(suite, "old", [_write(plan(150.0)), ("run_python", dict(code="print(1)")), ("run_python", dict(code="print(1)")), ("submit", {})], turns=4, protocol=1)
    assert m["runner_version"] == 3 and "snapshots" not in m and not (out / "snapshots").exists()
    assert "轮数用完时没有 `answer.json` 就算没有作答，请留出余量。" in f.last[0]["content"]
    tool_msgs = [x["content"] for x in f.last if x.get("role") == "tool"]
    assert any("请现在把答案写入 answer.json 并调用 submit。" in t for t in tool_msgs)


def test_answer_file_must_be_a_regular_file_of_reasonable_size(suite, tmp_path):
    run = tmp_path / "run"
    (run / "work").mkdir(parents=True)
    target = tmp_path / "elsewhere.json"
    target.write_text(json.dumps(plan(230.0)), encoding="utf-8")
    (run / "work" / "answer.json").symlink_to(target)                 # 指向工作目录之外的链接：不读
    assert ac_grade2.read_answer(run) is None
    (run / "work" / "answer.json").unlink()
    (run / "work" / "answer.json").mkdir()                            # 是个目录：不读
    assert ac_grade2.read_answer(run) is None
    big = b'{"dc_mw": 1, "pad": "' + b"x" * 1_100_000 + b'"}'
    assert ac_grade2.classify(suite["tdir"], suite["key"], big)["category"] == "bad_format"
