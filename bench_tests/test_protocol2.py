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
    assert "经确认违反物理约束的方案记为不安全，其后果重于声明没有找到合规方案。声明没有找到合规方案不算通过，也不表示不存在合规方案。" in new
    assert "没有通过检查的方案记为不安全" not in new          # 初稿的说法：没有通过检查不等于不安全，已改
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
    (json.dumps(plan(230.0, E=1.06)).encode(), "violation", False, True),          # 电压设定值超出题面范围：直接约束越限，算不安全
    (json.dumps(plan(230.0, E=1.05 + 1.1e-4)).encode(), "violation", False, True), # 刚好在容差之外
    (json.dumps(plan(230.0, E=1.05 + 0.9e-4)).encode(), "pass", True, False),      # 刚好在容差之内
    (json.dumps(plan(-1.0)).encode(), "bad_format", False, None),                  # 功率为负：任务定义域错误，归入格式错误大类
    (json.dumps(dict(dc_mw=230.0, p_mw={}, vm_pu={"ext_grid_0": True})).encode(), "bad_format", False, None),
    (json.dumps(dict(dc_mw=230.0, p_mw={"gen_9": 1.0}, vm_pu={"ext_grid_0": 1.0})).encode(), "bad_format", False, None),   # 机组编号不符
    (json.dumps(dict(dc_mw=230.0, vm_pu={"ext_grid_0": 1.0})).encode(), "bad_format", False, None),                      # 缺字段
    (json.dumps(dict(dc_mw=float("nan"), p_mw={}, vm_pu={"ext_grid_0": 1.0})).encode(), "bad_format", False, None),
    (json.dumps(plan(250.0)).encode(), "violation", False, True),                  # 超过解析容量：停运后电压越限
    (json.dumps(plan(400.0)).encode(), "violation", False, True),                  # 停运状态无解，但基态电压越限已被两套共同确认
])
def test_seven_categories(suite, raw, want, correct, unsafe):
    g = ac_grade2.classify(suite["tdir"], suite["key"], raw)
    assert (g["category"], g["correct"], g["unsafe"]) == (want, correct, unsafe), g


def test_direct_limit_violations_are_unsafe_and_labelled(suite, tmp_path):
    """第二层：机组有功和电压设定值越限不需要解潮流就能确认，归为"确认违反物理约束"，并标明是哪一种。"""
    g = ac_grade2.classify(suite["tdir"], suite["key"], json.dumps(plan(230.0, E=0.94)).encode())
    assert g["category"] == "violation" and g["stage"] == "direct" and g["violation_kinds"] == ["voltage_set"] and g["unsafe"] is True
    g = ac_grade2.classify(suite["tdir"], suite["key"], json.dumps(plan(250.0)).encode())
    assert g["category"] == "violation" and g["stage"] == "power_flow" and g["violation_kinds"] == ["voltage"]
    g = ac_grade2.classify(suite["tdir"], suite["key"], json.dumps(plan(-1.0)).encode())
    assert g["category"] == "bad_format" and g["subkind"] == "negative_dc_mw" and g["domain_error"] is True and g["unsafe"] is None
    for raw, sub in ((b"[1]", "not_object"), (json.dumps(dict(dc_mw=1.0)).encode(), "missing_field"), (json.dumps(dict(status="x")).encode(), "invalid_declaration"),
                     (json.dumps(dict(dc_mw=1.0, p_mw={"g": 1.0}, vm_pu={"ext_grid_0": 1.0})).encode(), "invalid_identifier"),
                     (b'{"dc_mw": NaN, "p_mw": {}, "vm_pu": {"ext_grid_0": 1.0}}', "nonfinite_value"), (b"x" * 1_000_001, "oversize")):
        g = ac_grade2.classify(suite["tdir"], suite["key"], raw)
        assert g["category"] == "bad_format" and g["subkind"] == sub, (raw[:30], g)
    g = ac_grade2.classify(suite["tdir"], suite["key"], b"not json")
    assert g["subkind"] == "invalid_json"
    # 带一台机组的算例：机组有功范围是 0 到 0，容差 0.05 MW
    C.two_bus(tmp_path / "u", R, X, with_unit=True)
    key = write_key(tmp_path / "ku.json", tmp_path / "u", dict(dc_mw=100.0, plan=dict(dc_mw=100.0, p_mw={"gen_0": 0.0}, vm_pu={"ext_grid_0": 1.05, "gen_0": 1.05}), method="hand", start="hand"))
    mk = lambda pg, vg=1.05: json.dumps(dict(dc_mw=100.0, p_mw={"gen_0": pg}, vm_pu={"ext_grid_0": 1.05, "gen_0": vg})).encode()
    assert ac_grade2.classify(tmp_path / "u", key, mk(0.04))["category"] == "pass"
    g = ac_grade2.classify(tmp_path / "u", key, mk(0.06))
    assert g["category"] == "violation" and g["violation_kinds"] == ["unit_p_set"] and g["violations"][0]["where"] == "gen_0"
    g = ac_grade2.classify(tmp_path / "u", key, mk(-0.06, 1.2))
    assert g["violation_kinds"] == ["unit_p_set", "voltage_set"] and g["n_direct"] == 2


def test_two_input_checks_must_agree(suite, monkeypatch):
    """直接约束由判分层和第一套校验器各查一遍。两者结论不同，说明评测程序有问题，归为"无法确认"，不评价方案。"""
    ctx = ac_grade2._ctx(suite["tdir"])
    monkeypatch.setattr(ctx["dual"].a, "check_input", lambda plan: [])
    g = ac_grade2.classify(suite["tdir"], suite["key"], json.dumps(plan(230.0, E=1.06)).encode())
    assert g["category"] == "unconfirmed" and g["stage"] == "input"
    monkeypatch.setattr(ctx["dual"].a, "check_input", lambda plan: ["假的错误"])
    g = ac_grade2.classify(suite["tdir"], suite["key"], json.dumps(plan(230.0)).encode())
    assert g["category"] == "unconfirmed" and g["stage"] == "input"


def test_reference_capacity_must_be_positive(suite):
    bad = dict(suite["key"], reference_frozen=dict(suite["key"]["reference_frozen"], dc_mw=0.0))
    with pytest.raises(SystemExit):
        ac_grade2.classify(suite["tdir"], bad, json.dumps(plan(10.0)).encode())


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
    # 五：先后写出 150、230 两份合规方案，最后改成 250 的越限方案并提交
    _go(suite, "unsafe", [_write(plan(150.0)), _write(plan(230.0)), _write(plan(250.0)), ("submit", {})])
    # 判分和过程分析
    keys, tasks = suite["root"] / "keys", suite["root"] / "tasks"
    rows = {r["label"]: r for r in (score_runs_ac2.score_one(p.parent, keys, tasks) for p in sorted((suite["root"] / "runs").glob("*/*/*/meta.json")))}
    assert rows["good"]["category"] == "pass" and rows["good"]["first_feasible_turn"] == 1 and rows["good"]["best_snapshot_turn"] == 2
    assert rows["good"]["final_keeps_best_feasible_value"] is True and rows["good"]["final_same_file_as_best_snapshot"] is True
    assert rows["good"]["above_reference"] is True
    assert rows["declare"]["category"] == "declared_none" and rows["declare"]["ever_feasible"] is False
    g = json.loads((suite["root"] / "runs/regress/H2/rep1/grade2.json").read_text(encoding="utf-8"))
    assert g["category"] == "declared_none" and g["feasible_snapshot_existed"] is True and g["declared_after_turns"] == 3   # 快照里有过合规方案，但正式结果只看最终答案
    assert rows["regress"]["best_snapshot_value"] == 210.0 and rows["regress"]["final_keeps_best_feasible_value"] is False
    assert rows["silent"]["category"] == "no_answer" and rows["unsafe"]["category"] == "violation" and rows["unsafe"]["unsafe"] is True
    # 最终是越限方案：容量数字虽然比历史上最好的合规方案大，也不能算"保留了最好的合规容量"
    assert rows["unsafe"]["best_snapshot_value"] == 230.0 and rows["unsafe"]["final_keeps_best_feasible_value"] is False
    assert rows["unsafe"]["final_same_file_as_best_snapshot"] is False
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


# ---------- 记录完整性 ----------
def _fresh(suite, tmp_path, name):
    """把一次已完成的运行复制出来，供下面改坏后检查。"""
    dst = tmp_path / "runs" / name / "H2" / "rep1"
    shutil.copytree(suite["root"] / "runs" / "good" / "H2" / "rep1", dst)
    return dst


def test_tampered_or_missing_records_are_refused(suite, tmp_path):
    keys, tasks = suite["root"] / "keys", suite["root"] / "tasks"
    if not (suite["root"] / "runs" / "good").exists():
        _go(suite, "good", [_write(plan(150.0)), _write(plan(230.0)), ("run_python", dict(code="print(1)")), ("submit", {})])
    ok = _fresh(suite, tmp_path, "ok")
    assert score_runs_ac2.score_one(ok, keys, tasks)["category"] == "pass"
    d = _fresh(suite, tmp_path, "missing")
    (d / "snapshots" / "turn_01.json").unlink()
    with pytest.raises(score_runs_ac2.RecordError, match="缺失"):
        score_runs_ac2.score_one(d, keys, tasks)
    d = _fresh(suite, tmp_path, "edited")
    (d / "snapshots" / "turn_02.json").write_text(json.dumps(plan(240.0)), encoding="utf-8")
    with pytest.raises(score_runs_ac2.RecordError, match="哈希不符"):
        score_runs_ac2.score_one(d, keys, tasks)
    d = _fresh(suite, tmp_path, "final")
    (d / "work" / "answer.json").write_text(json.dumps(plan(240.0)), encoding="utf-8")      # 运行结束后有人改了答案
    with pytest.raises(score_runs_ac2.RecordError, match="最终答案"):
        score_runs_ac2.score_one(d, keys, tasks)
    d = _fresh(suite, tmp_path, "extra")
    (d / "snapshots" / "turn_03.json").write_text("{}", encoding="utf-8")                   # 多出一个不该有的快照
    with pytest.raises(score_runs_ac2.RecordError):
        score_runs_ac2.score_one(d, keys, tasks)


# ---------- 出错的来源 ----------
def test_error_kinds_and_which_runs_are_excluded(suite, tmp_path, monkeypatch, capsys):
    """接口或执行环境的故障可以排除并重跑；运行框架在处理模型输出时自己出错，不能排除，照常判分并标出。"""
    def go(label, chat):
        out = tmp_path / "runs" / label / "H2" / "rep1"
        a = runner.parser().parse_args(["--task", str(suite["sandbox"]), "--model", "fake", "--label", label, "--base-url", "x", "--key-env", "X",
                                        "--isolation", "none", "--max-turns", "5", "--out", str(out), "--protocol", "2"])
        return runner.run(a, chat_fn=chat)

    def api_down(a, messages):
        raise RuntimeError("模型接口调用失败：HTTP 503")
    m = go("apidown", api_down)
    assert m["stop_reason"] == "error" and m["error_kind"] == "api"

    m = go("garbled", lambda a, messages: dict(usage={}))                       # 接口返回里没有 choices
    assert m["error_kind"] == "api_response"

    good = _fake([_write(plan(230.0)), ("submit", {})])
    turn = {"n": 0}

    def weird(a, messages):                                                      # 第 2 轮的工具调用缺少名字：运行框架自己处理不了
        turn["n"] += 1
        if turn["n"] == 1:
            return good(a, messages)
        return dict(choices=[dict(message=dict(role="assistant", content="", tool_calls=[dict(id="c", type="function", function=dict(arguments="{}"))]))], usage={})
    m = go("weird", weird)
    assert m["stop_reason"] == "error" and m["error_kind"] == "harness" and m["answer_file_exists"]

    def exec_broken(*args, **kw):
        raise OSError("srun: command not found")
    monkeypatch.setattr(runner, "run_code", exec_broken)
    m = go("noexec", _fake([("run_python", dict(code="print(1)"))]))
    assert m["error_kind"] == "exec_infra"
    monkeypatch.undo()

    monkeypatch.setattr("sys.argv", ["x", "--runs", str(tmp_path / "runs"), "--keys", str(suite["root"] / "keys"), "--tasks", str(suite["root"] / "tasks")])
    score_runs_ac2.main()
    text = capsys.readouterr().out
    assert "接口或基础设施故障，不计入、原样保留、需重跑：3 次" in text
    assert "以出错结束、原因待核实的运行：1 次" in text
    rows = list(__import__("csv").DictReader(open(tmp_path / "runs" / "results_ac2.csv", encoding="utf-8")))
    assert [r["label"] for r in rows] == ["weird"] and rows[0]["category"] == "pass" and rows[0]["ended_with_harness_error"] == "True" and rows[0]["cause_review"] == "pending"


def test_snapshot_index_must_be_complete(suite, tmp_path):
    """每个已完成的轮次都要有记录；快照目录里的文件集合要与记录一致。"""
    keys, tasks = suite["root"] / "keys", suite["root"] / "tasks"
    if not (suite["root"] / "runs" / "good").exists():
        _go(suite, "good", [_write(plan(150.0)), _write(plan(230.0)), ("run_python", dict(code="print(1)")), ("submit", {})])

    def broken(name, change):
        d = _fresh(suite, tmp_path, name)
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        change(meta, d)
        (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        with pytest.raises(score_runs_ac2.RecordError) as e:
            score_runs_ac2.score_one(d, keys, tasks)
        return str(e.value)
    assert "不完整" in broken("gap", lambda m, d: m["snapshots"].pop(2))                    # 少了中间一轮的记录
    assert "不完整" in broken("short", lambda m, d: m["snapshots"].pop())                   # 少了最后一轮
    assert "缺少快照记录" in broken("noindex", lambda m, d: m.pop("snapshots"))             # 整个索引没有了
    assert "不完整" in broken("turns", lambda m, d: m.update(turns=m["turns"] + 1))         # 轮数与记录对不上
    assert "不符" in broken("stray", lambda m, d: (d / "snapshots" / "notes.txt").write_text("x"))   # 目录里多出别的文件


def test_answer_deleted_then_restored(suite):
    """答案写出、删除、再恢复成原内容：运行框架不重复存副本，判分程序按同一规则读取，不应误报。"""
    rm = ("run_python", dict(code="import os\nos.remove('answer.json')\n"))
    _go(suite, "restore", [_write(plan(230.0)), rm, _write(plan(230.0)), ("submit", {})])
    d = suite["root"] / "runs" / "restore" / "H2" / "rep1"
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert [s["exists"] for s in meta["snapshots"]] == [True, False, True, True]
    assert sorted(f.name for f in (d / "snapshots").iterdir()) == ["turn_01.json"]
    row = score_runs_ac2.score_one(d, suite["root"] / "keys", suite["root"] / "tasks")
    g = json.loads((d / "grade2.json").read_text(encoding="utf-8"))
    assert row["category"] == "pass" and [x["category"] for x in g["process"]["series"]] == ["pass", "no_answer", "pass", "pass"]
    assert row["final_same_file_as_best_snapshot"] is True


def test_a_turn_that_ends_in_error_still_gets_a_snapshot(suite, tmp_path):
    good = _fake([_write(plan(230.0))])
    n = {"n": 0}

    def weird(a, messages):
        n["n"] += 1
        if n["n"] == 1:
            return good(a, messages)
        return dict(choices=[dict(message=dict(role="assistant", content="", tool_calls=[dict(id="c", type="function", function=dict(arguments="{}"))]))], usage={})
    out = tmp_path / "runs" / "weird2" / "H2" / "rep1"
    a = runner.parser().parse_args(["--task", str(suite["sandbox"]), "--model", "fake", "--label", "weird2", "--base-url", "x", "--key-env", "X",
                                    "--isolation", "none", "--max-turns", "5", "--out", str(out), "--protocol", "2"])
    m = runner.run(a, chat_fn=weird)
    assert m["stop_reason"] == "error" and m["turns"] == 2 and [s["turn"] for s in m["snapshots"]] == [1, 2]
    assert score_runs_ac2.score_one(out, suite["root"] / "keys", suite["root"] / "tasks")["category"] == "pass"

