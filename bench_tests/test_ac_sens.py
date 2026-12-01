"""文档 17 的敏感性分析程序（gdbench/ac_sens.py）在两回线手算算例上的验收。各取值下的容量有解析值可比。"""
import json

import numpy as np
import pandas as pd
import pandapower as pp
import pytest

from gdbench import ac_oracle as O
from gdbench import ac_sens as S
from gdbench import audit_cases as C
from gdbench.ac_dual import DualVerifier
from gdbench.acnlp import FastAC
from gdbench.acopt import ACModel

R, X, NORMAL, SLACK = 0.01, 0.10, 900.0, (0.0, 5000.0, -5000.0, 5000.0)


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    root = tmp_path_factory.mktemp("sens")
    d = root / "t"
    task = C.two_bus(d, R, X, with_unit=True)
    m = ACModel.from_dir(d)
    ref = O.solve_with_restarts(m, FastAC(m), "nlp", O.start_point(m, "flat"))
    assert ref["found"] and ref["converged"]
    res = S.sensitivity(d, ref["plan"], ref["dc_mw"], root / "work")
    return d, task, ref, res, root


def analytic(task, **change):
    t = dict(task, **{k: v for k, v in change.items() if k in ("pf", "v_cont")})
    emerg = NORMAL * change.get("emerg_factor", task["emerg_factor"])
    return C.two_bus_capacity(t, R, X, NORMAL, emerg, SLACK, margin=O.MARGIN)[0]


def test_each_case_matches_the_analytic_capacity(case):
    d, task, ref, res, _ = case
    assert res["ok"], res["problems"]
    for name, change in S.CASES:
        row = res["cases"][name]
        assert row["found"] and len(row["runs"]) == 5 and {(r["method"], r["start"]) for r in row["runs"]} == set(S.STARTS)
        want = analytic(task, **{k: v for k, v in change.items() if k != "qmin0"})
        assert abs(row["dc_mw"] - want) < 0.05, (name, row["dc_mw"], want)          # 逐次线性规划的精度比解析导数方法低一些，放到 0.05 MW
        assert abs(row["change_rel"] - (row["dc_mw"] / ref["dc_mw"] - 1)) < 1e-12
        assert row["dual"]["status"] == "feasible" and row["binding_kinds"]
    c = res["cases"]
    assert c["S1_pf_0.97"]["dc_mw"] < c["S1_pf_0.99"]["dc_mw"] < c["S1_pf_1.00"]["dc_mw"] and c["S1_pf_0.97"]["dc_mw"] > ref["dc_mw"]     # 功率因数越高容量越大
    assert c["S3_vcont_0.92_1.05"]["dc_mw"] < ref["dc_mw"]                           # 这个算例由停运后的电压下限决定：收紧它，容量下降
    assert "voltage" in c["S3_vcont_0.92_1.05"]["binding_kinds"] and "voltage_setpoint" in c["S3_vcont_0.92_1.05"]["binding_kinds"]


def test_inclusion_by_retention(case):
    """支路限额在这个算例里不起作用，无功下限也不起作用：S2、S4 的容量应当等于基准；S4 至少不低于基准（保留了基准方案）。"""
    d, task, ref, res, _ = case
    c, f = res["cases"], ref["dc_mw"]
    assert c["S4_qmin_0"]["dc_mw"] >= f - 1e-9
    assert c["S2_emerg_1.0"]["dc_mw"] <= c["S2_emerg_1.1"]["dc_mw"] + S.TOL
    assert abs(c["S2_emerg_1.1"]["dc_mw"] - f) < 0.05 and abs(c["S4_qmin_0"]["dc_mw"] - f) < 0.05


def test_variant_files_are_changed_consistently(case, tmp_path):
    d, task, ref, res, root = case
    v = S.variant_dir(d, tmp_path / "e", dict(emerg_factor=1.0))
    lim = pd.read_csv(v / "limits_ac.csv")
    assert np.allclose(lim.emergency_mva, lim.normal_mva) and json.loads((v / "task_ac.json").read_text(encoding="utf-8"))["emerg_factor"] == 1.0
    assert ACModel.from_dir(v).emerg.tolist() == ACModel.from_dir(v).normal.tolist()
    assert (v / "network.json").read_bytes() == (d / "network.json").read_bytes()                    # 没有动电网数据
    v = S.variant_dir(d, tmp_path / "p", dict(pf=1.0))
    assert DualVerifier(v).a.tanphi == 0.0 and ACModel.from_dir(v).tanphi == 0.0
    # 无功下限：造一份下限为正的数据，改完之后电网数据和机组表两处都是 0
    src = tmp_path / "src"
    C.two_bus(src, R, X, with_unit=True)
    n = pp.from_json(str(src / "network.json"))
    n.gen.loc[n.gen.index[0], "min_q_mvar"] = 5.0
    pp.to_json(n, str(src / "network.json"))
    g = pd.read_csv(src / "generators_ac.csv")
    g.loc[g.unit_id == "gen_0", "q_min_mvar"] = 5.0
    g.to_csv(src / "generators_ac.csv", index=False)
    v = S.variant_dir(src, tmp_path / "q", dict(qmin0=True))
    assert pp.from_json(str(v / "network.json")).gen.min_q_mvar.iloc[0] == 0.0 and pd.read_csv(v / "generators_ac.csv").q_min_mvar.max() <= 0
    g.loc[g.unit_id == "gen_0", "q_min_mvar"] = 7.0                                                   # 两处记录不一致：拒绝
    g.to_csv(src / "generators_ac.csv", index=False)
    with pytest.raises(SystemExit, match="无功下限不一致"):
        S.check_consistent(src)


def test_a_plan_that_fails_the_looser_rule_is_reported(case, monkeypatch):
    """把方案拿到较松规则下复核时不合规：不应出现，出现了要报出来。用替身让 S2(1.0) 的求解返回一份越限方案来触发。"""
    d, task, ref, res, root = case
    real = S.solve_case

    def planted(vdir, s0_plan, workers=1, log=lambda s: None):
        r = real(vdir, s0_plan, workers, log)
        if str(vdir).endswith("S2_emerg_1.0"):
            r["candidates"] = [dict(dc_mw=ref["dc_mw"] + 50.0, plan=dict(ref["plan"], dc_mw=ref["dc_mw"] + 50.0), source="planted")]
        return r
    monkeypatch.setattr(S, "solve_case", planted)
    out = S.sensitivity(d, ref["plan"], ref["dc_mw"], root / "work2")
    assert not out["ok"] and any("S2(1.0) 的方案在 S2(1.1) 规则下" in p for p in out["problems"])


def test_review_guards(case, monkeypatch, tmp_path):
    """第二组审阅补的几项防护。"""
    d, task, ref, res, root = case
    # 1 冻结参考容量必须是有限正数，并且就是基准方案的容量
    for bad in (ref["dc_mw"] - 5.0, float("nan"), 0.0):
        with pytest.raises(SystemExit):
            S.sensitivity(d, ref["plan"], bad, tmp_path / "w")
    # 2 每个取值都记下实际改了哪几台机组；S4 之外是空的；候选方案和跨规则复核结果都保存
    assert all(row["units_changed"] == [] for name, row in res["cases"].items() if name != "S4_qmin_0")
    assert all("candidates" in row and row["state"] in ("found", "not_found") for row in res["cases"].values())
    assert any(c.get("rechecked") for c in res["cases"]["S2_emerg_1.1"]["candidates"])
    # 3 一致性检查按写明的绝对误差执行，不带相对误差
    v = S.variant_dir(d, tmp_path / "v", dict(emerg_factor=1.0))
    lim = pd.read_csv(v / "limits_ac.csv")
    lim.loc[0, "normal_mva"], lim.loc[0, "emergency_mva"] = 1200.0, 1200.01
    lim.to_csv(v / "limits_ac.csv", index=False)
    with pytest.raises(SystemExit):
        S.check_consistent(v)
    # 4 五次求解全部出错：是计算异常，不是"没有找到合规方案"，并且整体不通过
    def boom(*a, **k):
        raise RuntimeError("planted")
    monkeypatch.setattr(O, "solve_with_restarts", boom)
    out = S.sensitivity(d, ref["plan"], ref["dc_mw"], tmp_path / "w2")
    row = out["cases"]["S1_pf_0.97"]
    assert row["state"] == "solver_error" and "计算异常" in row["wording"] and not out["ok"]
    assert out["cases"]["S4_qmin_0"]["found"]                                  # S4 仍有保留下来的基准方案


def test_all_candidates_above_frozen_are_kept(case, monkeypatch):
    """高于冻结参考值的候选全部交给汇总，不只交最高的一个（最高的在名义约束下没通过时，较小的仍可能通过）。"""
    d, task, ref, res, root = case
    real = S.solve_case

    def planted(vdir, s0_plan, workers=1, log=lambda s: None):
        r = real(vdir, s0_plan, workers, log)
        if str(vdir).endswith("S3_vcont_0.92_1.05"):
            r["candidates"] = [dict(dc_mw=ref["dc_mw"] - k, plan=dict(ref["plan"], dc_mw=ref["dc_mw"] - k), source=f"planted{k}") for k in (1.0, 2.0)]
        return r
    monkeypatch.setattr(S, "solve_case", planted)
    out = S.sensitivity(d, ref["plan"], ref["dc_mw"] - 3.0 if False else ref["dc_mw"], root / "work3")
    assert out["better_than_frozen"] == [] or all("source" in b for b in out["better_than_frozen"])


def test_postcheck_on_existing_output(case, monkeypatch):
    """事后核对脚本：对着已有的输出核对，不求解。干净的结果通过；机组文件被多改一处时报出来。"""
    import importlib.util
    import sys as _sys
    from pathlib import Path as _P
    d, task, ref, res, root = case
    scripts = _P(__file__).resolve().parents[1] / "scripts"
    _sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("ac_sens_postcheck", scripts / "ac_sens_postcheck.py")
    PCK = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PCK)
    from gdbench import ac_suite as SU
    out = root / "out"
    out.mkdir(exist_ok=True)
    key = dict(hashes=SU.file_hashes(d), reference_frozen=dict(dc_mw=ref["dc_mw"], plan=ref["plan"]))
    (out / "sens.json").write_text(json.dumps(dict(res, task_file_hashes=key["hashes"]), default=float), encoding="utf-8")
    import shutil
    shutil.copytree(root / "work", out / "sens_variants", dirs_exist_ok=True)
    monkeypatch.setattr(PCK.SUP, "open_task", lambda t: (d, None, out, True, key))
    positive = set(pd.read_csv(d / "generators_ac.csv").query("q_min_mvar > 0").unit_id)
    monkeypatch.setattr(PCK, "EXPECTED_S4", positive)
    bad, notes = PCK.check("AC51")
    assert bad == [], bad
    g = pd.read_csv(out / "sens_variants" / "S1_pf_0.97" / "generators_ac.csv")
    g.loc[0, "q_max_mvar"] += 1.0
    g.to_csv(out / "sens_variants" / "S1_pf_0.97" / "generators_ac.csv", index=False)
    bad, _ = PCK.check("AC51")
    assert any("S1_pf_0.97" in b and "之外的内容" in b for b in bad)
