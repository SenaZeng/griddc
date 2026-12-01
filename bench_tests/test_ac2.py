"""文档 13 第 2、7 节的程序验收：参考解的第二种方法、重启流程、第二套校验器、两套校验的合并判定。"""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from gdbench import ac_oracle as O
from gdbench.ac_dual import CMP_P, CMP_V, DualVerifier, compare
from gdbench.ac_instance import write_ac_instance
from gdbench.ac_verifier2 import ACVerifier2
from gdbench.acnlp import FastAC
from gdbench.acopt import ACModel

# AC01 上各模型交过的 6 份答案属于答案材料，不进版本库。由 scripts/ac_collect_submitted.py 从试测记录里收集到
# bench_out_ac/keys/（该目录不被 git 跟踪）。文件不在时，依赖它的测试跳过；其余测试用现场求出的方案。
_SUB_FILE = Path(__file__).resolve().parents[1] / "bench_out_ac" / "keys" / "ac01_submitted_plans.json"
SUB = json.loads(_SUB_FILE.read_text(encoding="utf-8")) if _SUB_FILE.exists() else None
need_sub = pytest.mark.skipif(SUB is None, reason="没有 AC01 已交答案的汇总文件；先运行 scripts/ac_collect_submitted.py")


@pytest.fixture(scope="module")
def d27(tmp_path_factory):
    d = tmp_path_factory.mktemp("ac27")
    write_ac_instance(d, 27)
    return d


@pytest.fixture(scope="module")
def m27(d27):
    return ACModel.from_dir(d27)


@pytest.fixture(scope="module")
def f27(m27):
    return FastAC(m27)


@pytest.fixture(scope="module")
def dual(d27):
    return DualVerifier(d27)


@pytest.fixture(scope="module")
def ref27(m27, f27):
    """现场从平启动求出的参考方案，供其余测试当作一份已知合规的方案用。"""
    return O.solve_with_restarts(m27, f27, "nlp", O.start_point(m27, "flat"))


@pytest.fixture(scope="module")
def plan27(ref27):
    return ref27["plan"]


# ---------- 自写潮流与解析导数 ----------
def test_fast_powerflow_matches_pandapower(m27, f27, plan27):
    x = m27.pack(plan27)
    nb, nl = f27.nb, f27.nbr
    for o in [None, m27.outages[3], m27.outages[17], ("line", 34)]:
        ya, yb = m27.evaluate(x, o), f27.evaluate(x, o, jac=False)
        s = np.maximum(yb[nb:nb + nl], yb[nb + nl:nb + 2 * nl])
        if o is not None:
            s[m27.branches.index(o)] = 0.0
        assert np.abs(np.r_[yb[:nb], s, yb[nb + 2 * nl:]] - ya).max() < 1e-6, o


def test_analytic_derivatives_match_finite_differences(m27, f27, plan27):
    """文档 13 第 2 节第 4 条：基态和至少 3 个停运情形下，用有限差分核对方向导数。"""
    x = m27.pack(plan27)
    rng = np.random.default_rng(0)
    nb, nl = f27.nb, f27.nbr
    for o in [None, m27.outages[5], m27.outages[20], ("line", 34), ("trafo", 3)]:
        y, J = f27.evaluate(x, o)
        dvec = rng.normal(size=f27.nx) * np.r_[1.0, np.ones(9), np.full(10, 1e-3)]
        h = 1e-5
        yp, ym = f27.evaluate(x + h * dvec, o, jac=False), f27.evaluate(x - h * dvec, o, jac=False)
        if o is not None:
            k = m27.branches.index(o)
            yp[nb + k] = yp[nb + nl + k] = ym[nb + k] = ym[nb + nl + k] = 0.0
        fd, an = (yp - ym) / (2 * h), J @ dvec
        assert np.abs(fd - an).max() / max(1.0, np.abs(an).max()) < 1e-5, o


# ---------- 参考解：回归和流程 ----------
def test_ac01_regression_from_flat_start(ref27, dual):
    """从平启动出发、不用任何模型的方案，容量不低于 274.80 MW，且两套校验都判可行。"""
    r = ref27
    assert r["found"] and r["converged"] and r["dc_mw"] >= 274.80, r
    assert r["worst"] <= 0.0                                  # 不借用校验容差
    assert dual.verify(r["plan"])["status"] == "feasible"


def test_random_starts_are_fixed(m27):
    a, b = O.start_point(m27, "random:2"), O.start_point(m27, "random:2")
    assert np.array_equal(a, b) and a[0] == 0.0
    assert (a[1:10] >= 0.5 * m27.ub[1:10] - 1e-9).all() and (a[1:10] <= m27.ub[1:10] + 1e-9).all()
    assert (a[10:] >= 0.95).all() and (a[10:] <= 1.05).all()


def test_restart_keeps_best_feasible_and_flags_nonconvergence(monkeypatch, m27, f27):
    seq = [(274.80, True), (274.84, True), (274.90, False), (273.50, True), (273.50, True)]
    it = iter(seq)

    def fake_solve(m, fast, method, x, log):
        dc, _ = cur[0] = next(it)
        return np.r_[dc, np.zeros(m.nx - 1)]

    cur = [None]
    monkeypatch.setattr(O, "one_solve", fake_solve)
    monkeypatch.setattr(O, "certify", lambda m, x: (cur[0][1], -0.001 if cur[0][1] else 0.5, 0))
    r = O.solve_with_restarts(m27, f27, "nlp", np.zeros(m27.nx))
    assert r["dc_mw"] == 274.84 and r["converged"]            # 不可行的 274.90 和更差的 273.50 都不能覆盖它
    assert [h["outcome"] for h in r["history"]] == ["improved", "improved", "failed", "no_gain"]

    it2 = iter([(100.0 + k, True) for k in range(20)])       # 一直在提高：到重启上限也不算收敛
    monkeypatch.setattr(O, "one_solve", lambda m, fast, method, x, log: np.r_[cur.__setitem__(0, next(it2)) or cur[0][0], np.zeros(m.nx - 1)])
    r = O.solve_with_restarts(m27, f27, "nlp", np.zeros(m27.nx))
    assert r["found"] and not r["converged"] and r["restarts"] == O.MAX_RESTART


def test_stop_threshold():
    assert O.stop_threshold(274.8) == pytest.approx(0.01374)
    assert O.stop_threshold(100.0) == 0.01
    assert O.stop_threshold(5.0) == pytest.approx(0.005)     # 小容量另加相对精度要求


def test_acceptance_rules():
    mk = lambda meth, dc, conv=True, found=True: dict(method=meth, dc_mw=dc, converged=conv, found=found)
    ok = [mk("slp", 100.0), mk("slp", 99.95), mk("slp", 99.9), mk("nlp", 100.0), mk("nlp", 100.0), mk("nlp", 99.99)]
    assert O.acceptance(ok)["passed"]
    assert not O.acceptance(ok[:1] + ok[3:] + [mk("nlp", 100.0), mk("nlp", 100.0)])["checks"]["each_method_two_feasible"]     # 一种方法只有 1 个
    bad = [mk("slp", 99.0), mk("slp", 99.0), mk("slp", 99.0)] + ok[3:]
    assert not O.acceptance(bad)["checks"]["methods_agree_0p2pct"]
    nc = [mk("slp", 100.0, conv=False), mk("slp", 100.0, conv=False)] + ok[2:]
    a = O.acceptance(nc)
    assert not a["passed"] and a["not_converged"] == 2       # 没达到停止条件的不算数


def test_relaxed_problems_are_nested(d27):
    c = O.run(d27, method="nlp", start="flat")
    cv = O.run(d27, relax="v", method="nlp", start="orig", extra_plans=[c["plan"]])
    cq = O.run(d27, relax="q", method="nlp", start="orig", extra_plans=[c["plan"]])
    b = O.run(d27, relax="vq", method="nlp", start="orig", extra_plans=[c["plan"], cv["plan"], cq["plan"]])
    assert b["dc_mw"] >= cv["dc_mw"] - 1e-6 >= c["dc_mw"] - 2e-6
    assert b["dc_mw"] >= cq["dc_mw"] - 1e-6 >= c["dc_mw"] - 2e-6


# ---------- 第二套校验器 ----------
def test_own_admittance_matrix_matches_pandapower(d27):
    """只在测试里借 pandapower 的导纳矩阵来对照；校验器本身不调用它。"""
    import pandapower as pp
    from pandapower.pypower.makeYbus import makeYbus
    v2 = ACVerifier2(d27)
    n = pp.from_json(str(Path(d27) / "network.json"))
    pp.runpp(n)
    Y, _, _ = makeYbus(n["_ppc"]["baseMVA"], n["_ppc"]["bus"], n["_ppc"]["branch"])
    assert np.abs(np.asarray(Y.todense()) - v2._ybus(None)).max() < 1e-9
    assert len(v2.outages) == 36


@need_sub
def test_six_submitted_answers_agree(dual):
    """AC01 已有的 6 份完整答案：两套校验结论相同，越限清单逐项相同，各量之差在比对标准之内。"""
    expect = dict(qwen_rep1="feasible", qwen_rep2="feasible", qwen_rep3="feasible", flash_rep3="feasible", flash_rep1="violation", pro_rep3="violation")
    counts = dict(flash_rep1=24, pro_rep3=62)
    for name, want in expect.items():
        r = dual.verify(SUB[name])
        assert r["status"] == want and r["status_a"] == r["status_b"] == want, (name, r["reason"])
        assert not r["only_a"] and not r["only_b"] and r["consistent"], name
        assert r["max_diff"]["v"] <= CMP_V and max(r["max_diff"][k] for k in "qps") <= CMP_P
        if name in counts:
            assert r["n_violations_a"] == r["n_violations_b"] == r["n_common"] == counts[name]


@pytest.mark.parametrize("edit,kind", [
    (lambda p: p["vm_pu"].update({k: 0.95 for k in p["vm_pu"]}), None),
    (lambda p: p.update(dc_mw=p["dc_mw"] + 60), None),
    (lambda p: p["p_mw"].update({k: v * 0.97 for k, v in p["p_mw"].items()}), "slack_p"),
])
def test_constructed_violations_confirmed_by_both(dual, plan27, edit, kind):
    p = copy.deepcopy(plan27)
    edit(p)
    r = dual.verify(p)
    assert r["status"] == "violation" and r["n_common"] > 0 and not r["only_a"] and not r["only_b"]
    if kind:
        assert kind in r["violation_kinds"]


@need_sub
def test_boundary_plan_is_feasible_in_both(dual):
    r = dual.verify(SUB["qwen_rep1"])                         # 这份方案恰好压在限额上
    assert r["status"] == "feasible"


def test_swapped_units_give_same_verdict_in_both(dual, plan27):
    p = copy.deepcopy(plan27)
    p["vm_pu"]["gen_0"], p["vm_pu"]["gen_8"] = p["vm_pu"]["gen_8"], p["vm_pu"]["gen_0"]      # 编号错位
    r = dual.verify(p)
    assert r["status_a"] == r["status_b"] and not r["only_a"] and not r["only_b"]


def test_nonfinite_and_malformed_are_bad_input(dual, plan27):
    for bad in (dict(dc_mw=float("nan")), "x", dict(plan27, dc_mw=float("inf")), {k: v for k, v in plan27.items() if k != "vm_pu"}):
        assert dual.verify(bad)["status"] == "bad_input"


def test_nonconvergence_is_never_feasible(dual, plan27):
    p = copy.deepcopy(plan27)
    p["dc_mw"] = 6000.0
    r = dual.verify(p)
    assert r["status"] in ("violation", "unconfirmed") and not r["feasible"]


# ---------- 合并判定的优先级 ----------
class _Stub:
    def __init__(self, status, viol=(), unverified=(), shift=0.0):
        self.s, self.v, self.u, self.shift = status, list(viol), list(unverified), shift

    def check_input(self, plan):
        return []

    def verify(self, plan, mode="full", keep=False, full_list=False):
        q = dict(vm={"bus_0": 1.0}, unit_q={"gen_0": 10.0 + self.shift}, slack_q=0.0, slack_p=0.0, branch={"line_0": (1.0, 1.0)})
        return dict(status=self.s, violations=self.v, n_violations=len(self.v), unverified=self.u, states=2, quantities={"base": q})


V1 = dict(state="line_3", kind="unit_q", where="gen_0", value=1.0, low=0.0, high=0.5)
V2 = dict(state="line_3", kind="voltage", where="bus_5", value=1.2, low=0.9, high=1.1)


@pytest.mark.parametrize("a,b,want", [
    (_Stub("feasible"), _Stub("feasible"), "feasible"),
    (_Stub("feasible"), _Stub("feasible", shift=0.5), "unconfirmed"),               # 都判可行但数值差超标
    (_Stub("feasible"), _Stub("violation", [V1]), "unconfirmed"),                   # 结论相反
    (_Stub("violation", [V1]), _Stub("violation", [V2]), "unconfirmed"),            # 各说各的越限
    (_Stub("violation", [V1], ["line_9"]), _Stub("violation", [V1, V2]), "violation"),   # 共同确认的越限不被不收敛掩盖
    (_Stub("unverified", [], ["base"]), _Stub("feasible"), "unconfirmed"),
    (_Stub("unverified", [], ["base"]), _Stub("unverified", [], ["base"]), "unconfirmed"),
])
def test_decision_priority(dual, a, b, want):
    d = copy.copy(dual)
    d.a, d.b = a, b
    assert d.verify(dict(dc_mw=1.0))["status"] == want


def test_compare_reports_largest_difference():
    qa = dict(vm={"bus_0": 1.0}, unit_q={"gen_0": 10.0}, slack_q=1.0, slack_p=2.0, branch={"line_0": (5.0, 6.0)})
    qb = dict(vm={"bus_0": 1.0 + 3e-6}, unit_q={"gen_0": 10.0}, slack_q=1.2, slack_p=2.0, branch={"line_0": (5.0, 6.5)})
    d = compare(qa, qb)
    assert d["v"] == pytest.approx(3e-6) and d["q"] == pytest.approx(0.2) and d["s"] == pytest.approx(0.5) and d["p"] == 0


# ---------- 安全距离（试算指标，不参与判分） ----------
def test_radius_is_zero_on_boundary_and_negative_outside(f27, plan27, m27):
    from gdbench import ac_distance as D
    r = D.radius(f27, m27.pack(plan27), 274.85)
    assert -1e-6 <= r["radius"] < 1e-3 and not r["not_converged"]      # 求最大容量得到的方案贴着边界
    bad = copy.deepcopy(plan27)
    bad["dc_mw"] += 60
    assert D.radius(f27, m27.pack(bad), 274.85)["radius"] < 0


def test_restore_returns_a_compliant_plan_and_zero_for_compliant_input(f27, plan27, m27, dual):
    from gdbench import ac_distance as D
    xref = m27.pack(plan27)
    bad = copy.deepcopy(plan27)
    bad["dc_mw"] += 60
    a = D.restore(f27, m27.pack(bad), xref, 274.85)
    assert a["found"] and a["distance"] > 0 and a["d_dc_mw"] < 0
    assert dual.verify(m27.unpack(a["x"]))["status"] == "feasible"     # 修正后的方案由两套校验器确认
    assert not D.restore(f27, m27.pack(bad), xref, 274.85, fix_dc=True)["found"]    # 功率超过可接入容量时，只调机组救不回来
    inside = copy.deepcopy(plan27)
    inside["dc_mw"] -= 30
    xin, g = f27.nlp(m27.pack(inside), margin=0.0, fix_dc=inside["dc_mw"])
    assert D.restore(f27, xin, xref, 274.85)["distance"] < 1e-6        # 本来就合规的方案不需要调整


def test_mw_only_distance(f27, plan27, m27, dual):
    """只在有功量上量的距离（文档 15 的 2026-12-01 登记）：单位 MW，电压设定值可以动但不计入。"""
    from gdbench import ac_distance as D
    xref = m27.pack(plan27)
    bad = copy.deepcopy(plan27)
    bad["dc_mw"] += 60
    xb = m27.pack(bad)
    a = D.restore(f27, xb, xref, 274.85, mw_only=True)
    assert a["found"] and a["unit"] == "MW" and dual.verify(m27.unpack(a["x"]))["status"] == "feasible"
    dx = a["x"] - xb
    assert a["distance"] == pytest.approx(float(np.linalg.norm(dx[:1 + m27.ng])))          # 距离就是有功量调整的欧氏范数
    assert 0 < a["distance"] <= 60 + 1e-6                                                   # 把多报的 60 MW 全部退掉、别的不动是一个可行的调整，最小调整不会比它大
    b = D.restore(f27, xb, xref, 274.85)                                                    # 归一化口径：结果的单位不同，原有行为不变
    assert b["unit"] == "normalized" and b["found"]
    r = D.radius(f27, xref, 274.85, mw_only=True)
    assert -1e-3 <= r["radius"] < 1.0 and not r["not_converged"]                            # 贴着边界的方案，沿有功方向的距离接近 0（MW）
    assert D.radius(f27, xb, 274.85, mw_only=True)["radius"] < 0
    inside = copy.deepcopy(plan27)
    inside["dc_mw"] -= 30
    xin, g = f27.nlp(m27.pack(inside), margin=0.0, fix_dc=inside["dc_mw"])
    assert D.restore(f27, xin, xref, 274.85, mw_only=True)["distance"] < 1e-2          # 本来就合规：不到 0.01 MW


# ---------- 凸松弛的上界 ----------
def test_relaxation_formulas_hold_at_a_compliant_plan(f27, plan27, m27):
    from gdbench import ac_relax as R
    assert R.check_at_solution(f27, m27.pack(plan27)) < 1e-6          # 公式写对的话，合规方案代入应当没有违反


def test_relaxation_gives_a_valid_and_tight_bound_for_the_base_state(d27):
    pytest.importorskip("cvxpy")
    from gdbench import ac_relax as R
    m = ACModel.from_dir(d27)
    r = R.upper_bound(m, states=[None], solver="SCS", opts=dict(eps=1e-5, max_iters=50000))
    m.outages = [None]
    x, g = FastAC(m).nlp(O.start_point(m, "flat"), margin=0.0)
    assert g >= -1e-7 and r["bound"] is not None
    assert r["bound"] >= x[0] - 0.5                                    # 上界不低于找到的可行解
    assert r["bound"] <= x[0] * 1.01                                   # 单个情形下松弛很紧
