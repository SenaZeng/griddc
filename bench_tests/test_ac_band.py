"""文档 22 的容差带程序（gdbench/ac_band.py）在两回线手算算例上的验收。各档的容量有解析值可比。"""
import numpy as np
import pytest

from gdbench import ac_band as B
from gdbench import ac_oracle as O
from gdbench import audit_cases as C
from gdbench.ac_dual import DualVerifier
from gdbench.acnlp import FastAC
from gdbench.acopt import ACModel

R, X = 0.01, 0.10
ARGS = (900.0, 1080.0, (0.0, 5000.0, -5000.0, 5000.0))


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    d = tmp_path_factory.mktemp("band") / "t"
    task = C.two_bus(d, R, X, with_unit=True)
    m = ACModel.from_dir(d)
    ref = O.solve_with_restarts(m, FastAC(m), "nlp", O.start_point(m, "flat"))        # "冻结的参考方案"：默认缓冲 +0.001 下求得
    assert ref["found"] and ref["converged"]
    # 各档的解析容量。平衡机电压设定值是决策量，上限 1.05 由变量的上下界限定，不随缓冲放宽（文档 22 第 3 节）；
    # 缓冲为正时，母线电压的上限约束把它压到 1.05 − 0.01·m。所以设定值取 min(1.05, 1.05 − 0.01·m)。
    analytic = {lv: C.two_bus_capacity(task, R, X, *ARGS, E=min(task["v_set"][1], task["v_set"][1] - 0.01 * lv), margin=lv)[0] for lv in B.LEVELS}
    return d, DualVerifier(d), ref["plan"], ref["dc_mw"], analytic


def test_band_matches_the_analytic_capacity_at_each_level(case):
    d, dual, ref, ref_mw, analytic = case
    r = B.band(d, dual, ref, ref_mw)
    got = [x["dc_mw"] for x in r["levels"]]
    assert got[0] == ref["dc_mw"] and r["levels"][0]["source"] == ["frozen_reference", None] and r["levels"][0]["runs"] == []     # +0.001 档不重算
    for lv, x in zip(B.LEVELS, got):
        assert abs(x - analytic[lv]) < 2e-3, (lv, x, analytic[lv])                   # 每一档都与扣除相应缓冲后的解析容量一致
    assert r["monotone"] and got[0] < got[1] < got[2] < got[3]
    assert abs(r["width_mw"] - (analytic[-0.009] - analytic[0.001])) < 4e-3 and r["width_rel"] == r["width_mw"] / ref_mw
    assert r["best_known_nominal_mw"] == got[1] and r["best_known_accepted_mw"] == got[3] and not r["notes"]
    for lv, x in zip(B.LEVELS, r["levels"]):
        assert x["status"] == "feasible" and x["margin"] >= lv - B.EPS                 # 两项确认都满足


def test_passing_standard_tolerance_is_not_enough_for_a_tighter_level(case):
    """最松一档的方案能通过标准容差下的合并判定，却不满足名义约束：它不能算 0.000 档或 +0.001 档的方案。"""
    d, dual, ref, ref_mw, analytic = case
    r = B.band(d, dual, ref, ref_mw)
    loose = r["levels"][3]["plan"]
    c = B.confirm(d, dual, loose)
    assert c["standard_ok"] and c["margin"] < 0
    assert B.level_ok(c, -0.009) and not B.level_ok(c, 0.0) and not B.level_ok(c, 0.001)
    tight = B.confirm(d, dual, ref)
    assert all(B.level_ok(tight, lv) for lv in B.LEVELS)                               # 较紧档位的方案在所有较松档位都有效
    assert abs(tight["margin_a"] - tight["margin_b"]) < 1e-3                            # 两套校验器算出的余量接近


def test_candidate_retention_covers_a_solver_that_finds_nothing(case, monkeypatch):
    """求解器在某一档什么也没找到时，该档按候选保留取更紧一档的方案，四档仍然不减，并留下求解记录。"""
    d, dual, ref, ref_mw, analytic = case
    monkeypatch.setattr(B, "_solve", lambda *a, **k: dict(found=False, converged=False, solver_dc=None, history=[dict(round=0, outcome="planted")], best=None))
    r = B.band(d, dual, ref, ref_mw)
    assert [x["dc_mw"] for x in r["levels"]] == [ref["dc_mw"]] * 4 and r["monotone"] and r["width_mw"] == 0.0
    assert all(x["source"] == ["frozen_reference", None] for x in r["levels"]) and len(r["levels"][1]["runs"]) == 2


def test_reference_that_fails_its_own_level_is_reported(case):
    d, dual, ref, ref_mw, analytic = case
    worse = dict(ref, dc_mw=analytic[-0.005])                                          # 冒充参考方案：实际只满足 −0.005 档
    r = B.band(d, dual, worse, ref_mw)
    assert any("不满足 +0.001 档" in n for n in r["notes"]) and r["levels"][0]["dc_mw"] is None and r["frozen_reference_mw"] == ref_mw


def test_flag_threshold():
    assert B.FLAG == 0.005 and B.LEVELS == (0.001, 0.0, -0.005, -0.009) and B.EPS == 1e-4
