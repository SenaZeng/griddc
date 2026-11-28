"""交流题校验器的测试：经确认合规的方案要通过；人工构造的各类错误方案要被查出，并归到正确的类别。"""
import copy
import json
from pathlib import Path

import pytest

from gdbench.ac_instance import write_ac_instance
from gdbench.ac_verifier import ACVerifier

PLANS = json.loads((Path(__file__).parent / "data" / "ac_plans_bus15.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def v(tmp_path_factory):
    d = tmp_path_factory.mktemp("ac01")
    write_ac_instance(d, 15)
    return ACVerifier(d)


def test_known_feasible_plans_pass(v):
    for name in ("zero", "max"):
        r = v.verify(PLANS[name])
        assert r["status"] == "feasible" and r["feasible"] and r["states"] == 36 and r["n_violations"] == 0, (name, r)


def test_too_much_load_is_caught(v):
    p = copy.deepcopy(PLANS["max"])
    p["dc_mw"] += 40
    r = v.verify(p)
    assert r["status"] == "violation" and not r["feasible"]


def test_shifting_generation_to_slack_is_caught(v):
    p = copy.deepcopy(PLANS["max"])
    p["p_mw"] = {k: x * 0.97 for k, x in p["p_mw"].items()}          # 少发的部分全压到平衡机上
    r = v.verify(p)
    assert r["status"] == "violation" and "slack_p" in r["violation_kinds"]


def test_low_voltage_setpoints_are_caught(v):
    p = copy.deepcopy(PLANS["max"])
    p["vm_pu"] = {k: 0.95 for k in p["vm_pu"]}
    r = v.verify(p)
    assert r["status"] == "violation" and {"voltage", "unit_q", "slack_q"} & set(r["violation_kinds"])


def test_redispatch_towards_a_congested_corridor_is_caught(v):
    p = copy.deepcopy(PLANS["max"])
    a, b = sorted(p["p_mw"], key=p["p_mw"].get)[0], sorted(p["p_mw"], key=p["p_mw"].get)[-1]
    p["p_mw"][a], p["p_mw"][b] = p["p_mw"][a] + 150, p["p_mw"][b] - 150
    r = v.verify(p)
    assert not r["feasible"]


BAD = {
    "不是对象": lambda p: "abc",
    "缺 dc_mw": lambda p: {k: x for k, x in p.items() if k != "dc_mw"},
    "dc_mw 为 NaN": lambda p: dict(p, dc_mw=float("nan")),
    "dc_mw 为无穷大": lambda p: dict(p, dc_mw=float("inf")),
    "dc_mw 为负": lambda p: dict(p, dc_mw=-5.0),
    "dc_mw 为字符串": lambda p: dict(p, dc_mw="220"),
    "dc_mw 为布尔": lambda p: dict(p, dc_mw=True),
    "缺一台机组": lambda p: dict(p, p_mw={k: x for k, x in list(p["p_mw"].items())[1:]}),
    "多一台机组": lambda p: dict(p, p_mw=dict(p["p_mw"], gen_99=10.0)),
    "给平衡机指定有功": lambda p: dict(p, p_mw=dict(p["p_mw"], ext_grid_0=500.0)),
    "有功为 null": lambda p: dict(p, p_mw=dict(p["p_mw"], gen_0=None)),
    "有功超上限": lambda p: dict(p, p_mw=dict(p["p_mw"], gen_0=5000.0)),
    "有功为负": lambda p: dict(p, p_mw=dict(p["p_mw"], gen_0=-1.0)),
    "缺平衡机电压": lambda p: dict(p, vm_pu={k: x for k, x in p["vm_pu"].items() if k != "ext_grid_0"}),
    "电压设定值超上限": lambda p: dict(p, vm_pu=dict(p["vm_pu"], gen_0=1.08)),
    "电压设定值低于下限": lambda p: dict(p, vm_pu=dict(p["vm_pu"], gen_0=0.90)),
    "电压为 NaN": lambda p: dict(p, vm_pu=dict(p["vm_pu"], gen_0=float("nan"))),
    "p_mw 是列表": lambda p: dict(p, p_mw=list(p["p_mw"].values())),
}


@pytest.mark.parametrize("name", list(BAD))
def test_bad_input_is_rejected(v, name):
    r = v.verify(BAD[name](copy.deepcopy(PLANS["max"])))
    assert r["status"] == "bad_input" and not r["feasible"] and r["errors"], name


def test_absurd_plan_is_never_feasible(v):
    p = copy.deepcopy(PLANS["max"])
    p["dc_mw"] = 6000.0                                            # 潮流多半不收敛：不通过，且不与确认的越限混为一谈
    r = v.verify(p)
    assert not r["feasible"] and r["status"] in ("unverified", "violation")


def test_tolerance_is_small(v):
    """容差只吸收数值误差：比参考方案多 1 MW 就应当被查出（参考方案离限额不到 0.1 MVA）。"""
    p = copy.deepcopy(PLANS["max"])
    p["dc_mw"] += 1.0
    assert not v.verify(p)["feasible"]


def test_relaxed_modes_only_relax_what_they_say(v):
    """放宽模式只放开指定的那一类限额：电压设定值压低后，完整规则报电压或无功越限；放开电压和无功后，这两类不再报，其余照查。"""
    p = copy.deepcopy(PLANS["max"])
    p["vm_pu"] = {k: 0.95 for k in p["vm_pu"]}
    full = v.verify(p)
    assert {"voltage", "unit_q", "slack_q"} & set(full["violation_kinds"])
    relaxed = v.verify(p, mode="relaxed_vq")
    assert not ({"voltage", "unit_q", "slack_q"} & set(relaxed["violation_kinds"]))
    only_q = v.verify(p, mode="relaxed_q")
    assert not ({"unit_q", "slack_q"} & set(only_q["violation_kinds"]))
    over = copy.deepcopy(PLANS["max"])
    over["dc_mw"] += 60
    assert not v.verify(over, mode="relaxed_vq")["feasible"]          # 支路和平衡机有功在放宽模式下照查
    with pytest.raises(ValueError):
        v.verify(p, mode="anything")


def test_gate_uses_full_precision():
    from gdbench.ac_gate import evaluate
    run = lambda mw, ok=True, b=(): dict(ok=ok, dc_mw=mw, binding=list(b))
    near = [[0.1, "line_19", "Q@gen_1", 0, 0, 0]]
    rec = dict(bus=1, A_dc_mw=300.0, C=dict(runs=[run(95.004, b=near), run(95.0), run(94.9)]), B=dict(runs=[run(100.0), run(99.0)]))
    e = evaluate(rec)                       # 降幅 4.996%，四舍五入后是 5.00%，但不应通过
    assert not e["gates"]["g2_drop_at_least_5pct"] and not e["passed"]
    rec["C"]["runs"][0]["dc_mw"] = 94.9
    assert evaluate(rec)["gates"]["g2_drop_at_least_5pct"]
    rec["C"]["runs"][2]["ok"] = False       # 有一个初值没有得到合规方案：第一道门禁不过
    assert not evaluate(rec)["gates"]["g1_c_all_starts_feasible_and_positive"]
    rec["C"]["runs"][2]["ok"] = True
    rec["C"]["runs"][0]["binding"] = [[0.1, "line_17", "S@line_11", 0, 0, 0]]      # 贴边的只有支路约束：第四道门禁不过
    assert not evaluate(rec)["gates"]["g4_vq_constraint_binding"]


def test_ac_grading(tmp_path):
    from gdbench.ac_grade import grade_ac, write_key
    write_ac_instance(tmp_path / "t", 15)
    key = write_key(tmp_path / "k.json", tmp_path / "t", dict(dc_mw=PLANS["max"]["dc_mw"], plan=PLANS["max"], method="slp", start="file"))
    g = grade_ac(tmp_path / "t", key, PLANS["max"])
    assert g["correct"] and g["feasible"] and abs(g["ratio"] - 1) < 1e-12 and not g["improved_reference"]
    low = copy.deepcopy(PLANS["zero"])                       # 合规但容量为零：不算通过，记为保守，不记为不安全
    g = grade_ac(tmp_path / "t", key, low)
    assert g["feasible"] and not g["correct"] and g["conservative"] and not g["unsafe"]
    high = copy.deepcopy(PLANS["max"])
    high["dc_mw"] += 40                                      # 报了一个校验不过的容量：不安全
    g = grade_ac(tmp_path / "t", key, high)
    assert not g["correct"] and g["unsafe"] and g["violation_kinds"]
    g = grade_ac(tmp_path / "t", key, dict(dc_mw=float("nan")))
    assert g["status"] == "bad_input" and not g["correct"]
    with pytest.raises(SystemExit):                          # 没通过校验的方案不能写成参考解
        write_key(tmp_path / "k2.json", tmp_path / "t", dict(dc_mw=high["dc_mw"], plan=high, method="x", start="x"))


def test_grading_stops_when_task_files_changed(tmp_path):
    from gdbench.ac_grade import grade_ac, write_key
    write_ac_instance(tmp_path / "t", 15)
    key = write_key(tmp_path / "k.json", tmp_path / "t", dict(dc_mw=PLANS["max"]["dc_mw"], plan=PLANS["max"], method="slp", start="file"))
    with open(tmp_path / "t" / "limits_ac.csv", "a") as f:
        f.write("\n")                                        # 题库文件被改动过
    with pytest.raises(SystemExit):
        grade_ac(tmp_path / "t", key, PLANS["max"])
    with pytest.raises(SystemExit):                          # 参考容量与参考方案里的功率对不上
        write_ac_instance(tmp_path / "t2", 15)
        write_key(tmp_path / "k2.json", tmp_path / "t2", dict(dc_mw=PLANS["max"]["dc_mw"] + 1, plan=PLANS["max"], method="slp", start="file"))


def test_prompt_states_every_rule():
    from gdbench.prompts_ac import render_ac
    from gdbench.ac_instance import RULES
    text = render_ac(dict(RULES, bus=27, task_id="AC01"))
    for needle in ("母线 27", "0.95 到 1.05", "0.90 到 1.10", "enforce_q_lims=False", "distributed_slack=False", "iwamoto_nr", "tan(arccos 0.95)",
                   "已经是研究时刻的负荷", "不要再缩放", "generators_ac.csv` 为准", "0.0001", "至少 6 位"):
        assert needle in text, needle
    for leak in ("271", "534", "直流模型", "直流潮流", "rundcpp", "参考", "SLP", "SQP", "高估"):   # 不透露容量数值、直流对照和参考解的做法
        assert leak not in text, leak
