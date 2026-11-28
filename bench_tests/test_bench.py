"""评测集的自动测试。重点是校验器：既要接受正确的方案，也要拒绝每一种违规的方案。
运行：pytest -q bench_tests
"""
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pytest

from gdbench import generate, grade, instance, oracle, selfcheck
from gdbench.verifier import Verifier

PHI, RHO, D = 0.3, 0.15, 6


@pytest.fixture(scope="module")
def week():
    """一个峰值周的 N-1 柔性算例：电网变体、oracle 模型、校验器、参考方案。"""
    vp = generate.variant_params(13026)
    net, limits = instance.make_variant(**vp)
    d = tempfile.mkdtemp()
    instance.write_instance(d, net, limits, instance.horizon_profile("W"), {})
    m, v = oracle.Model(d), Verifier(d)
    bus = 6
    f = oracle.flexible(m, bus, "A", True, PHI, RHO, D)
    P = round(f["rigid"] + 0.6 * (f["value"] - f["rigid"]), 1)
    s = oracle.flex_lp(f["U"], PHI, RHO, D, None, mode="min_defer", P=P)
    return dict(dir=d, m=m, v=v, bus=bus, P=P, d=s["d"], r=s["r"], best=s["deferred_mwh"], U=f["U"], rigid=f["rigid"], flex=f["value"])


def plan(w, d=None, r=None, **kw):
    return w["v"].check_plan(w["bus"], w["P"], w["d"] if d is None else d, w["r"] if r is None else r, True, PHI, RHO, D, **kw)


# ---------- oracle 与校验器互相印证 ----------
def test_oracle_matches_verifier_on_rigid_capacity(week):
    for n1 in (False, True):
        o = oracle.rigid(week["m"], week["bus"], "A", n1)["value"]
        assert abs(o - week["v"].max_rigid_by_bisection(week["bus"], n1)) < 1e-4


def test_oracle_hourly_headroom_matches_verifier(week):
    assert np.abs(week["U"] - week["v"].hourly_max_by_bisection(week["bus"], True)).max() < 1e-4


def test_islanding_detection_agrees(week):
    m, v = week["m"], week["v"]
    assert {b for b, x in zip(m.bids, m.bridge) if x} == {b for b in v.branches if b not in v.outages()}


def test_superposition_matches_direct_power_flow(week):
    """校验器的"单位响应叠加"与直接跑一次完整直流潮流的结果一致（含一条支路停运）。"""
    import copy, warnings
    import pandapower as pp
    v = week["v"]
    out = v.outages()[3]
    net = copy.deepcopy(v.net)
    h, pdc = 0.9, 80.0
    net.load["p_mw"] = net.load.p_mw * h
    ratio = (v.peak.sum() * h + pdc) / v.pmax_total
    for tab in ("gen", "sgen"):
        getattr(net, tab)["p_mw"] = getattr(net, tab).max_p_mw * ratio
    pp.create_load(net, bus=week["bus"], p_mw=pdc)
    tab, idx = out.rsplit("_", 1)
    getattr(net, tab).loc[int(idx), "in_service"] = False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pp.rundcpp(net)
    ref = np.nan_to_num(np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]))
    load = h * v.peak
    load[v.bpos[week["bus"]]] += pdc
    pred = v.response(out) @ (load - ratio * v.pmax_bus)
    assert np.allclose(np.abs(pred), np.abs(ref), atol=1e-6)


# ---------- 校验器：应通过的方案 ----------
def test_reference_plan_passes(week):
    assert plan(week)["feasible"]


def test_different_but_valid_plan_passes(week):
    """与参考方案不同、但同样合规的方案：在一个空闲小时同时多推迟、多补算 1 MW。"""
    t = int(np.argmin(week["d"] + week["r"]))
    d, r = week["d"].copy(), week["r"].copy()
    d[t] += 1.0
    r[t] += 1.0
    ck = plan(week, d, r)
    assert ck["feasible"] and ck["deferred_mwh"] > week["best"]


# ---------- 校验器：应拒绝的方案 ----------
def test_rejects_branch_overload(week):
    z = np.zeros(len(week["d"]))
    ck = plan(week, z, z)  # 额定功率高于刚性容量却完全不推迟
    assert not ck["feasible"] and ck["network_violations"]


def test_rejects_plan_that_ignores_n1(week):
    """只按正常状态做的方案，在 N-1 下应被拒绝。"""
    U0 = oracle.rigid(week["m"], week["bus"], "A", False)["U"]
    s = oracle.flex_lp(U0, PHI, RHO, D, None, mode="min_defer", P=week["P"])
    ck = plan(week, s["d"], s["r"])
    assert not ck["feasible"] and any(x.get("outage") for x in ck["network_violations"])


def test_rejects_late_makeup(week):
    shift = D + 2
    r = np.concatenate([np.zeros(shift), week["r"][:-shift]])
    r[-1] += week["r"].sum() - r.sum()
    assert "补算超过时限" in plan(week, None, r)["schedule_violations"]


def test_rejects_early_makeup():
    T = 10
    d = np.zeros(T); r = np.zeros(T)
    d[5] = 5.0; r[2] = 5.0   # 第 3 小时就补算第 6 小时才推迟的任务
    assert "提前补算（R > C）" in Verifier.check_schedule(100.0, d, r, 0.3, 0.15, 4)


def test_rejects_leftover_backlog(week):
    r = week["r"].copy()
    r[int(np.flatnonzero(r > 0)[-1])] = 0.0
    assert "期末仍有积压" in plan(week, None, r)["schedule_violations"]


def test_rejects_over_budget(week):
    assert "超过推迟预算" in plan(week, eps=1e-6)["schedule_violations"]


def test_rejects_too_deep_deferral_and_too_fast_makeup():
    T = 10
    d = np.zeros(T); r = np.zeros(T)
    d[2] = 40.0; r[3] = 40.0
    v = Verifier.check_schedule(100.0, d, r, 0.3, 0.15, 4)
    assert "推迟功率超过 phi*P" in v and "补算功率超过 rho*P" in v


def test_rolling_deferral_is_allowed():
    """滚动方案合规：每小时补上一小时推迟的任务，同时推迟本小时的新任务。"""
    T = 12
    d = np.zeros(T); r = np.zeros(T)
    d[1:9] = 10.0
    r[2:10] = 10.0
    assert Verifier.check_schedule(100.0, d, r, 0.3, 0.15, 1) == []


def test_rule_b_dispatch_checks(week):
    v, m, bus = week["v"], week["m"], week["bus"]
    T = len(v.h)
    P = 50.0
    hr = m.headroom(bus, "B", False)
    disp = {}
    for h in m.h:
        for gid, x in m.unit_dispatch(hr.dispatch_at(float(h), P)).items():
            disp.setdefault(gid, []).append(x)
    assert v.check_operation(bus, np.full(T, P), "B", False, dispatch=disp, tol_mw=1e-3)["feasible"]
    gid = next(iter(disp))
    bad = dict(disp); bad[gid] = list(np.array(disp[gid]) + 5.0)   # 功率不平衡
    assert not v.check_operation(bus, np.full(T, P), "B", False, dispatch=bad, tol_mw=1e-3)["feasible"]
    bad = dict(disp); bad[gid] = [v.gens[gid][1] + 50.0] * T        # 超过机组最大出力
    assert any(x["type"] == "gen_bound" for x in v.check_operation(bus, np.full(T, P), "B", False, dispatch=bad)["violations"])


# ---------- 校验器：不合法的输入一律拒绝 ----------
BAD_SERIES = [
    ("NaN", [float("nan")] * 10),
    ("无穷大", [float("inf")] * 10),
    ("null", None),
    ("含 null 元素", [1.0, None] + [0.0] * 8),
    ("字符串", "abc"),
    ("含字符串元素", ["1 MW"] + [0.0] * 9),
    ("二维数组", [[0.0] * 10, [0.0] * 10]),
    ("长度不对", [0.0] * 9),
    ("字典", {"a": 1}),
    ("布尔数组", [True] * 10),
]


@pytest.mark.parametrize("name,bad", BAD_SERIES)
def test_check_schedule_rejects_bad_input(name, bad):
    good = [0.0] * 10
    assert Verifier.check_schedule(100.0, bad, good, 0.3, 0.15, 4) != []
    assert Verifier.check_schedule(100.0, good, bad, 0.3, 0.15, 4) != []


def test_check_schedule_rejects_bad_P():
    good = [0.0] * 10
    for P in (float("nan"), float("inf"), None, "100", True):
        assert Verifier.check_schedule(P, good, good, 0.3, 0.15, 4) != []


def test_plan_with_bad_input_is_not_counted_as_feasible(week):
    T = len(week["d"])
    key = dict(truth=week["best"], gap_full=0.01, gap_zero=0.10,
               params=dict(bus=week["bus"], P=week["P"], n1=True, phi=PHI, rho=RHO, D=D))
    for bad in ([float("nan")] * T, [0.0] * (T - 1), None, "x", [[0.0] * T]):
        ck = week["v"].check_plan(week["bus"], week["P"], bad, [0.0] * T, True, PHI, RHO, D)
        assert not ck["feasible"] and ck["bad_input"]
        g = grade.grade_plan(week["dir"], dict(d=bad, r=[0.0] * T), key)
        assert g["status"] == "bad_input" and not g["correct"] and "feasible" not in g
    assert grade.grade_plan(week["dir"], dict(d=[0.0] * T), key)["status"] == "bad_input"   # 缺字段
    assert grade.grade_file(week["dir"], dict(key, kind="plan"), "not a dict")["status"] == "bad_input"


def test_check_operation_rejects_bad_input(week):
    v, bus = week["v"], week["bus"]
    T = len(v.h)
    for bad in ([float("nan")] * T, [0.0] * (T + 1), None, [-5.0] * T):
        assert not v.check_operation(bus, bad, "A", False)["feasible"]
    assert not v.check_operation(bus, [10.0] * T, "B", False, dispatch=None)["feasible"]
    assert not v.check_operation(bus, [10.0] * T, "B", False, dispatch={"no_such_gen": [1.0] * T})["feasible"]
    assert not v.check_operation(bus, [10.0] * T, "B", False, dispatch={g: [float("nan")] * T for g in v.gens})["feasible"]
    assert not v.check_operation(bus, [10.0] * T, "B", False, dispatch={})["feasible"]   # 缺少机组


# ---------- oracle：两阶段求解不改变主目标 ----------
def test_two_stage_keeps_main_objective(week):
    U = week["U"]
    s1 = oracle.flex_lp(U, PHI, RHO, D, None, mode="max_P", main_only=True)
    two = oracle.max_flexible(U, PHI, RHO, D)
    assert two["P"] == pytest.approx(s1["P"], rel=1e-12)
    assert two["deferred_mwh"] <= s1["deferred_mwh"] + 1e-6      # 第二阶段只会让推迟电量更少
    assert oracle.flex_lp(U, PHI, RHO, D, None, mode="min_defer", P=two["P"] * 1.001)["status"] == 2   # 明确不可行


# ---------- 判分 ----------
KEY = dict(truth=200.0, tol_rel=0.005, tol_abs=0.1, unsafe_direction="high",
           fingerprints={"E1_slack_takes_increment": dict(value=260.0, distinct=True),
                         "E1_file_dispatch_slack": dict(value=260.5, distinct=True),
                         "E4_n1_normal_limits": dict(value=150.0, distinct=True),
                         "E8_no_deadline": dict(value=150.2, distinct=True),
                         "E8_no_rho": dict(value=170.0, distinct=True),
                         "E8_no_budget": dict(value=170.3, distinct=True),
                         "E2_no_generation_limit": dict(value=200.0, distinct=False)})


def test_grade_numeric():
    assert grade.grade_numeric(200.9, KEY)["correct"]
    g = grade.grade_numeric(230.0, KEY)
    assert not g["correct"] and g["unsafe"] and g["fingerprint_match"] == "unknown" and g["evidence"] == "none"
    g = grade.grade_numeric(260.2, KEY)       # 两个二级类别，同属"发电规则"一级类别
    assert g["fingerprint_match"] == "level1_only" and g["error_level1"] == ["dispatch_rule"]
    g = grade.grade_numeric(170.1, KEY)       # 同属"柔性约束遗漏"
    assert g["fingerprint_match"] == "level1_only" and len(g["error_level2"]) == 2
    g = grade.grade_numeric(150.1, KEY)       # 跨一级类别，标为多重匹配
    assert g["fingerprint_match"] == "multiple" and g["conservative"] and g["evidence"] == "numeric_match"
    for bad in ("abc", None, float("nan"), float("inf"), True, [200.0], "200"):
        assert grade.grade_numeric(bad, KEY)["status"] == "bad_input"


def test_unsafe_direction_reversed_for_min_phi():
    key = dict(truth=0.10, tol_rel=0.005, tol_abs=0.002, unsafe_direction="low", fingerprints={})
    assert grade.grade_numeric(0.05, key)["unsafe"]          # 少签了柔性条款，不安全
    assert grade.grade_numeric(0.20, key)["conservative"]
    assert grade.grade_numeric(0.1015, key)["correct"]


def test_rule_b_answer_needs_feasible_dispatch(week):
    """规则 B 的容量题：数值对但没交出力、或出力不合规，都不算对。"""
    m, v, bus = week["m"], week["v"], week["bus"]
    import tempfile
    vp = generate.variant_params(13026)
    net, limits = instance.make_variant(**vp)
    d = tempfile.mkdtemp()
    instance.write_instance(d, net, limits, instance.horizon_profile("S"), {})
    ms = oracle.Model(d)
    rg = oracle.rigid(ms, bus, "B", True)
    truth = rg["value"]
    disp = {g: [x] for g, x in ms.unit_dispatch(rg["hr"].dispatch_at(1.0, truth * (1 - 1e-7))).items()}
    key = dict(kind="rigid", truth=truth, tol_rel=0.005, tol_abs=0.1, unsafe_direction="high", fingerprints={},
               params=dict(bus=bus, rule="B", n1=True))
    assert grade.grade_file(d, key, dict(value=truth, dispatch=disp))["correct"]
    g = grade.grade_file(d, key, dict(value=truth))
    assert g["value_correct"] and not g["dispatch_feasible"] and not g["correct"]
    g = grade.grade_file(d, key, dict(value=truth * 1.2, dispatch=disp))          # 多报容量，出力对不上
    assert not g["correct"] and g["unsafe"] and not g["dispatch_feasible"]


def test_flex_answer_records_rigid_value():
    key = dict(kind="flex", truth=103.1, rigid=77.8, tol_rel=0.005, tol_abs=0.1, unsafe_direction="high",
               fingerprints={}, params=dict(bus=1, rule="A", n1=False))
    g = grade.grade_file(".", key, dict(value=103.1, rigid_value=77.8))
    assert g["correct"] and g["rigid_value_correct"] and g["reported_gain_pct"] == pytest.approx(32.519, abs=0.01)
    g = grade.grade_file(".", key, dict(value=103.1))                 # 附加项缺失不影响主评分
    assert g["correct"] and not g["rigid_value_correct"]
    g = grade.grade_file(".", key, dict(value=103.1, rigid_value=103.1))   # 报告"柔性没有增益"
    assert g["reported_gain_pct"] == 0.0 and not g["rigid_value_correct"]


def test_grade_set():
    key = dict(truth=[["line_5", "line_21"], ["line_5", "trafo_0"]], mode="all")
    full = [{"branch": "line_5", "outage": "line_21"}, {"branch": "line_5", "outage": "trafo_0"}]
    assert grade.grade_set(full, key)["correct"]
    g = grade.grade_set(full[:1], key)
    assert not g["correct"] and g["jaccard"] == pytest.approx(0.5)
    assert grade.grade_set(full[:1], dict(key, mode="any"))["correct"]


def test_grade_plan(week):
    key = dict(truth=week["best"], gap_full=0.01, gap_zero=0.10,
               params=dict(bus=week["bus"], P=week["P"], n1=True, phi=PHI, rho=RHO, D=D))
    g = grade.grade_plan(week["dir"], dict(d=list(week["d"]), r=list(week["r"])), key)
    assert g["correct"] and g["optimality_gap"] < 1e-6
    z = [0.0] * len(week["d"])
    g = grade.grade_plan(week["dir"], dict(d=z, r=z), key)
    assert not g["correct"] and g["unsafe"]


# ---------- 试测循环（用脚本冒充模型，不访问任何接口） ----------
def _fake_model(script):
    """script: 每轮返回的 (工具名, 参数) 列表；None 表示这一轮只说话不调用工具。"""
    it = iter(script)

    def chat(a, messages):
        step = next(it)
        calls = [] if step is None else [dict(id="c1", type="function", function=dict(name=step[0], arguments=json.dumps(step[1])))]
        return dict(choices=[dict(message=dict(role="assistant", content="", reasoning_content="想一想", tool_calls=calls))],
                    usage=dict(prompt_tokens=100, completion_tokens=10))
    return chat


def test_runner_and_scoring(tmp_path):
    import json as _json
    from gdbench import runner, score_runs
    src = Path("bench_out")
    if not (src / "keys" / "T01.json").exists():
        pytest.skip("需要先生成题库")
    key = _json.loads((src / "keys" / "T01.json").read_text())
    task = tmp_path / "sandbox" / "T01"
    shutil.copytree(src / "tasks" / "T01", task)

    def go(label, script, turns=6):
        a = runner.parser().parse_args(["--task", str(task), "--model", "fake", "--label", label, "--base-url", "x", "--key-env", "X",
                                        "--isolation", "none", "--max-turns", str(turns), "--out", str(tmp_path / "runs" / label / "T01" / "rep1")])
        return runner.run(a, chat_fn=_fake_model(script))

    write = lambda v: ("run_python", dict(code=f"import json, os\nprint(sorted(os.listdir('.')))\njson.dump({{'value': {v}}}, open('answer.json', 'w'))"))
    m = go("good", [("run_python", dict(code="print(open('prompt.md').read()[:50])")), write(key["truth"]), ("submit", {})])
    tr = (tmp_path / "runs/good/T01/rep1/transcript.jsonl").read_text()
    assert m["runner_version"] == 3
    assert m["stop_reason"] == "submitted" and m["python_runs"] == 2 and m["python_errors"] == 0 and m["prompt_tokens"] == 300
    m = go("unsafe", [("run_python", dict(code="raise ValueError('x')")), write(key["truth"] * 1.3), ("submit", {})])
    assert m["python_errors"] == 1
    m = go("silent", [None, ("run_python", "不是 JSON 对象"), ("no_such_tool", {})], turns=3)
    assert m["stop_reason"] == "max_turns" and not m["submitted"] and m["bad_tool_calls"] == 2 and not m["answer_file_exists"]
    with pytest.raises(SystemExit):          # 不覆盖已有记录
        go("good", [("submit", {})])

    rows = {r["label"]: r for r in (score_runs.score_one(p.parent, src / "keys", src / "tasks")
                                    for p in sorted((tmp_path / "runs").glob("*/*/*/meta.json")))}
    assert rows["good"]["correct"] and rows["good"]["status"] == "answered"
    assert not rows["unsafe"]["correct"] and rows["unsafe"]["unsafe"]
    assert rows["silent"]["status"] == "no_answer" and not rows["silent"]["correct"]
    # 模型的工作目录里只有题目文件、它自己的脚本和答案
    assert sorted(p.name for p in (tmp_path / "runs/good/T01/rep1/work").iterdir()) == sorted(
        ["answer.json", "generators.csv", "limits.csv", "load_profile.csv", "network.json", "prompt.md", "step_01.py", "step_02.py", "task.json"])


def test_nothing_runs_after_submit_and_symlink_answers_are_rejected(tmp_path):
    from gdbench import runner, score_runs
    src = Path("bench_out")
    if not (src / "keys" / "T01.json").exists():
        pytest.skip("需要先生成题库")
    task = tmp_path / "sandbox" / "T01"
    shutil.copytree(src / "tasks" / "T01", task)

    def chat(a, messages):                 # 同一次回复里先提交、再要求运行代码
        calls = [dict(id="c1", type="function", function=dict(name="submit", arguments="{}")),
                 dict(id="c2", type="function", function=dict(name="run_python", arguments=json.dumps(dict(code="open('after_submit.txt','w').write('x')"))))]
        return dict(choices=[dict(message=dict(role="assistant", content="", tool_calls=calls))], usage={})

    out = tmp_path / "runs" / "m" / "T01" / "rep1"
    a = runner.parser().parse_args(["--task", str(task), "--model", "fake", "--label", "m", "--base-url", "x", "--key-env", "X",
                                    "--isolation", "none", "--out", str(out)])
    m = runner.run(a, chat_fn=chat)
    assert m["stop_reason"] == "submitted" and m["python_runs"] == 0 and not (out / "work" / "after_submit.txt").exists()
    assert m["answer_sha256_at_submit"] is None
    secret = tmp_path / "secret.json"
    secret.write_text(json.dumps(dict(value=1.0)))
    (out / "work" / "answer.json").symlink_to(secret)       # 模型建了一个指向工作目录之外的链接
    row = score_runs.score_one(out, src / "keys", src / "tasks")
    assert row["status"] == "bad_input" and not row["correct"]
