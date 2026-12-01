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


def test_plans_that_pass_standard_checks_but_miss_their_level_are_kept_separately(case, monkeypatch):
    """求解某一档时得到的方案，通过了标准校验却不满足该档条件：不进入该档，但要计入"标准校验容差下的最佳已知接受容量"。
    另外，在较松档位求出、实际上满足名义约束的方案，记入补充的名义容量，不改动按档位顺序算出的结果。"""
    d, dual, ref, ref_mw, analytic = case
    m = ACModel.from_dir(d)
    real = FastAC.nlp

    def shifted(self, x0, margin=0.001, maxiter=300, log=lambda s: None, fix_dc=None):
        # 替身求解器：被要求按名义档求解时，实际按 −0.005 档求解（给出的方案超出名义约束，但在标准容差之内）
        return real(self, x0, margin=-0.005 if margin == 0.0 else margin, maxiter=maxiter, log=log, fix_dc=fix_dc)
    monkeypatch.setattr(FastAC, "nlp", shifted)
    r = B.band(d, dual, ref, ref_mw)
    lv0 = r["levels"][1]
    assert lv0["dc_mw"] == ref["dc_mw"] and lv0["source"] == ["frozen_reference", None]          # 名义档没有自己的有效方案，按候选保留取参考方案
    assert r["n_standard_only"] >= 1
    assert r["best_known_accepted_mw"] >= analytic[-0.009] - 2e-3                                 # 接受容量取到了最松的方案
    assert r["best_known_nominal_mw"] == ref["dc_mw"] and r["best_known_nominal_any_mw"] == ref["dc_mw"]
    assert r["best_known_accepted"]["margin"] < 0 and r["monotone"]


def test_nominal_supplement_can_come_from_a_looser_level(case, monkeypatch):
    d, dual, ref, ref_mw, analytic = case
    real = FastAC.nlp

    def conservative(self, x0, margin=0.001, maxiter=300, log=lambda s: None, fix_dc=None):
        # 替身求解器：名义档按 +0.001 求（偏保守），−0.005 档按 0 求（它的结果其实满足名义约束，而且比名义档自己的好）
        return real(self, x0, margin={0.0: 0.001, -0.005: 0.0}.get(margin, margin), maxiter=maxiter, log=log, fix_dc=fix_dc)
    monkeypatch.setattr(FastAC, "nlp", conservative)
    r = B.band(d, dual, ref, ref_mw)
    assert abs(r["best_known_nominal_mw"] - analytic[0.001]) < 2e-3                               # 按档位顺序算出的名义档结果不事后改
    assert abs(r["best_known_nominal_any_mw"] - analytic[0.0]) < 2e-3 and r["best_known_nominal_any"]["source"][0] == -0.005


def test_every_checked_candidate_is_saved_and_used_for_the_supplementary_numbers(case, monkeypatch):
    """某个初值下的中间结果不是该档最好的，却满足更严的名义约束：它不改变各档的取值，但要进入补充的名义容量，并且全部候选都要存下来。"""
    d, dual, ref, ref_mw, analytic = case
    real, calls = FastAC.nlp, {"n": 0}

    def staged(self, x0, margin=0.001, maxiter=300, log=lambda s: None, fix_dc=None):
        # 替身求解器：求 −0.009 档时，第一次给出的其实是名义档的方案（容量小一些，但满足名义约束），之后才给出真正的 −0.009 档方案；
        # 名义档和 −0.005 档则一律偏保守地按 +0.001 求。
        if margin == -0.009:
            calls["n"] += 1
            return real(self, x0, margin=0.0 if calls["n"] == 1 else -0.009, maxiter=maxiter, log=log, fix_dc=fix_dc)
        return real(self, x0, margin=0.001, maxiter=maxiter, log=log, fix_dc=fix_dc)
    monkeypatch.setattr(FastAC, "nlp", staged)
    r = B.band(d, dual, ref, ref_mw)
    assert abs(r["levels"][3]["dc_mw"] - analytic[-0.009]) < 2e-3                                   # −0.009 档取的是它最好的方案
    assert abs(r["best_known_nominal_mw"] - analytic[0.001]) < 2e-3                                 # 名义档按顺序算出的结果不变
    assert abs(r["best_known_nominal_any_mw"] - analytic[0.0]) < 2e-3                               # 中间那份满足名义约束的方案没有丢
    assert r["best_known_nominal_any"]["source"][0] == -0.009
    n_runs = sum(len(x["history"]) for lv in r["levels"] for x in lv["runs"])
    assert len(r["candidates"]) == n_runs + 1 and r["candidates"][0]["source"] == ["frozen_reference", None]      # 全部检查过的方案，加参考方案
    assert all(set(c) >= {"dc_mw", "source", "round", "status", "margin", "plan"} for c in r["candidates"])

