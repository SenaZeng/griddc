"""基础审计第三关：能用纸笔公式算出答案的小算例（文档 16 的 3.1 至 3.5，以及 4.2 的六类越限）。

对照物是 gdbench/audit_cases.py 里的解析公式，它们只用欧姆定律和功率平衡，不调用本项目的潮流、校验和优化代码。
被检验的是：两套交流校验器、交流参考解程序的两种方法、直流校验器、直流参考解程序。
"""
import math

import numpy as np
import pytest

from gdbench import ac_oracle as O
from gdbench import audit_cases as C
from gdbench import oracle
from gdbench.ac_dual import DualVerifier
from gdbench.acnlp import FastAC
from gdbench.acopt import ACModel
from gdbench.verifier import Verifier

R, X = 0.01, 0.10                       # 每回线路的标幺阻抗
TOL_B, TOL_A = 1e-7, 2e-4               # 第二套校验器（自写潮流，残差 1e-11）与第一套（pandapower，默认收敛精度）对解析解的允许差


def plan(dc, E, v2=None):
    return dict(dc_mw=float(dc), p_mw={} if v2 is None else {"gen_0": 0.0}, vm_pu={"ext_grid_0": E} if v2 is None else {"ext_grid_0": E, "gen_0": v2})


def both(dv, p):
    return dv.a.verify(p, keep=True, full_list=True), dv.b.verify(p, keep=True)


# ---------- 3.1 两节点交流潮流：各监视量与解析解一致 ----------
@pytest.mark.parametrize("pf", [0.95, 0.90, 1.0])
@pytest.mark.parametrize("P,E", [(50.0, 1.0), (180.0, 1.03), (240.0, 1.05)])
def test_two_bus_quantities_match_closed_form(tmp_path, pf, P, E):
    C.two_bus(tmp_path, R, X, rules=dict(pf=pf))
    dv = DualVerifier(tmp_path)
    assert dv.a.outages == dv.b.outages == [None, "line_0", "line_1"]
    tan = math.tan(math.acos(pf))
    for r, tol in zip(both(dv, plan(P, E)), (TOL_A, TOL_B)):
        for st, (Rs, Xs), share in (("base", (R / 2, X / 2), 2), ("line_0", (R, X), 1), ("line_1", (R, X), 1)):
            s, q = C.series_solution(E, Rs, Xs, P / 100, P * tan / 100), r["quantities"][st]
            assert abs(q["vm"]["bus_1"] - s["v"]) < tol * 1e-2 and abs(q["vm"]["bus_0"] - E) < 1e-12
            assert abs(q["slack_p"] - s["p_send"] * 100) < tol and abs(q["slack_q"] - s["q_send"] * 100) < tol
            assert len(q["branch"]) == share
            for sf, st_ in q["branch"].values():                     # 首端 = 电源电压 × 电流；末端 = 负荷视在功率；并联时各担一半
                assert abs(sf - s["s_send"] * 100 / share) < tol and abs(st_ - s["s_recv"] * 100 / share) < tol


def test_reactive_demand_sign_and_size(tmp_path):
    """滞后功率因数：数据中心吸收无功，电源送出的无功为正且大于 P·tanφ；功率因数为 1 时只剩线路的无功损耗。"""
    C.two_bus(tmp_path, R, X)
    q = both(DualVerifier(tmp_path), plan(200.0, 1.0))[1]["quantities"]["base"]
    assert q["slack_q"] > 200.0 * math.tan(math.acos(0.95)) > 65.7


# ---------- 充电电纳：空载线路末端电压升高、平衡机吸收无功 ----------
def test_open_line_charging(tmp_path):
    b = 0.20
    C.two_bus(tmp_path, R, X, b_pu=b, n_lines=1)
    dv = DualVerifier(tmp_path)
    v, qs, ps = C.open_line_voltage(1.0, R, X, b)
    assert v > 1.0 and qs < -19.0                                   # 约 −b·100 Mvar
    for r, tol in zip(both(dv, plan(0.0, 1.0)), (TOL_A, TOL_B)):
        q = r["quantities"]["base"]
        assert abs(q["vm"]["bus_1"] - v) < tol * 1e-2 and abs(q["slack_q"] - qs) < tol and abs(q["slack_p"] - ps) < tol


# ---------- 3.5 带非额定变比的变压器 ----------
@pytest.mark.parametrize("tap", [-2, 0, 2])
def test_transformer_with_tap(tmp_path, tap):
    C.tap_trafo(tmp_path, tap_pos=tap)
    dv = DualVerifier(tmp_path)
    assert dv.a.outages == dv.b.outages == [None]                   # 唯一的支路停运会解列，不在考核之列
    P, E = 120.0, 1.02
    Q = P * math.tan(math.acos(0.95))
    s = C.tap_trafo_solution(E, P / 100, Q / 100, tap_pos=tap)
    for r, tol in zip(both(dv, plan(P, E)), (TOL_A, TOL_B)):
        q = r["quantities"]["base"]
        assert abs(q["vm"]["bus_1"] - s["v"]) < tol * 1e-2
        assert abs(q["slack_p"] - s["p_send"] * 100) < tol and abs(q["slack_q"] - s["q_send"] * 100) < tol
        assert abs(q["branch"]["trafo_0"][0] - s["s_send"] * 100) < tol and abs(q["branch"]["trafo_0"][1] - s["s_recv"] * 100) < tol
    lo, hi = (C.tap_trafo_solution(E, P / 100, Q / 100, tap_pos=t)["v"] for t in (2, -2))
    assert lo < hi                                                  # 高压侧分接头调高，低压侧电压降低


# ---------- 4.2 六类约束：判定恰在解析边界处翻转 ----------
def _edge_cases():
    tan = math.tan(math.acos(0.95))
    E = 1.05
    wide = dict(v_base=[0.70, 1.05], v_cont=[0.70, 1.10])           # 让电压不参与，单独考察别的约束
    sol1 = lambda P: C.series_solution(E, R, X, P / 100, P * tan / 100)
    cases = []
    # 电压下限，停运状态：两回线断一回后阻抗为单回。容差 1e-4。
    p = C.p_at_voltage(E, R, X, tan, 0.90 - 1e-4) * 100
    cases.append(("电压偏低（停运后）", {}, lambda d, p=p: plan(p + d, E), 0.01, {("line_0", "voltage", "bus_1"), ("line_1", "voltage", "bus_1")}))
    # 电压下限，基态：单回线，没有可考核的停运。
    p = C.p_at_voltage(E, R, X, tan, 0.95 - 1e-4) * 100
    cases.append(("电压偏低（基态）", dict(n_lines=1), lambda d, p=p: plan(p + d, E), 0.01, {("base", "voltage", "bus_1")}))
    # 电压上限，基态：空载线路末端电压升高，V = E/|1 + z·jb/2|。
    k = abs(1 + complex(R, X) * complex(0, 0.10))
    cases.append(("电压偏高（基态）", dict(n_lines=1, b_pu=0.20), lambda d: plan(0.0, (1.05 + 1e-4) * k + d), 1e-6, {("base", "voltage", "bus_1")}))
    # 支路，基态用正常限额：首端视在功率 = E·I，大于末端。相对容差 5e-4。
    p = C.bisect(lambda P: sol1(P)["s_send"] * 100 - 200.0 * (1 + 5e-4), 0.0, 300.0)
    cases.append(("支路（基态，正常限额）", dict(n_lines=1, normal=200.0, emerg=400.0, rules=wide), lambda d, p=p: plan(p + d, E), 0.01, {("base", "branch", "line_0")}))
    # 支路，停运后用事故后限额：剩下的一回承担全部功率。
    p = C.bisect(lambda P: sol1(P)["s_send"] * 100 - 260.0 * (1 + 5e-4), 0.0, 300.0)
    cases.append(("支路（停运后，事故后限额）", dict(normal=250.0, emerg=260.0, rules=wide), lambda d, p=p: plan(p + d, E), 0.01,
                  {("line_0", "branch", "line_1"), ("line_1", "branch", "line_0")}))
    # 平衡机有功上限：负荷加线损。容差 0.05 MW。
    p = C.bisect(lambda P: sol1(P)["p_send"] * 100 - (150.0 + 0.05), 0.0, 300.0)
    cases.append(("平衡机有功偏高", dict(n_lines=1, slack=(0.0, 150.0, -5000.0, 5000.0), rules=wide), lambda d, p=p: plan(p + d, E), 0.01, {("base", "slack_p", "ext_grid_0")}))
    # 平衡机有功下限：出力低于下限。
    p = C.bisect(lambda P: sol1(P)["p_send"] * 100 - (100.0 - 0.05), 0.0, 300.0)
    cases.append(("平衡机有功偏低", dict(n_lines=1, slack=(100.0, 5000.0, -5000.0, 5000.0), rules=wide), lambda d, p=p: plan(p - d, E), 0.01, {("base", "slack_p", "ext_grid_0")}))
    # 平衡机无功上限、下限。
    p = C.bisect(lambda P: sol1(P)["q_send"] * 100 - (80.0 + 0.05), 0.0, 300.0)
    cases.append(("平衡机无功偏高", dict(n_lines=1, slack=(0.0, 5000.0, -5000.0, 80.0), rules=wide), lambda d, p=p: plan(p + d, E), 0.01, {("base", "slack_q", "ext_grid_0")}))
    p = C.bisect(lambda P: sol1(P)["q_send"] * 100 - (50.0 - 0.05), 0.0, 300.0)
    cases.append(("平衡机无功偏低", dict(n_lines=1, slack=(0.0, 5000.0, 50.0, 5000.0), rules=wide), lambda d, p=p: plan(p - d, E), 0.01, {("base", "slack_q", "ext_grid_0")}))
    # 机组无功上限、下限：Q = V2·(V2 − E)/X，三个状态（基态和两回线各断一回）里都一样。
    three = lambda kind: {(s, kind, "gen_0") for s in ("base", "line_0", "line_1")}
    v_hi = (1 + math.sqrt(1 + 4 * C.UNIT_X * (80.0 + 0.05) / 100)) / 2
    cases.append(("机组无功偏高", dict(with_unit=True, unit_q=(-50.0, 80.0)), lambda d: plan(50.0, 1.0, v_hi + d), 1e-6, three("unit_q")))
    v_lo = (1 + math.sqrt(1 - 4 * C.UNIT_X * (50.0 + 0.05) / 100)) / 2
    cases.append(("机组无功偏低", dict(with_unit=True, unit_q=(-50.0, 80.0)), lambda d: plan(50.0, 1.0, v_lo - d), 1e-6, three("unit_q")))
    return cases


EDGE = _edge_cases()


@pytest.mark.parametrize("name,kw,make,step,want", EDGE, ids=[c[0] for c in EDGE])
def test_verdict_flips_exactly_at_the_analytic_limit(tmp_path, name, kw, make, step, want):
    """make(−step) 恰在"限额加容差"以内，应判合规；make(+step) 恰在其外，应判越限，且越限清单正好是预期的那几项。"""
    C.two_bus(tmp_path, R, X, **kw)
    dv = DualVerifier(tmp_path)
    inside, outside = dv.verify(make(-step)), dv.verify(make(+step))
    assert inside["status"] == "feasible" and inside["status_a"] == inside["status_b"] == "feasible", (name, inside)
    assert outside["status"] == "violation" and not outside["only_a"] and not outside["only_b"], (name, outside)
    for r in both(dv, make(+step)):
        assert {(v["state"], v["kind"], v["where"]) for v in r["violations"]} == want, name


# ---------- 3.2 两节点的最大可送功率：参考解程序与解析值一致 ----------
ORACLE_CASES = [
    ("停运后电压", {}, "voltage@outage"),
    ("基态电压", dict(rules=dict(v_base=[1.00, 1.05])), "voltage@base"),
    ("停运后支路", dict(normal=250.0, emerg=280.0), "branch@outage"),
    ("平衡机有功", dict(slack=(0.0, 200.0, -5000.0, 5000.0)), "slack_p@outage"),
]


@pytest.mark.parametrize("name,kw,binding", ORACLE_CASES, ids=[c[0] for c in ORACLE_CASES])
def test_reference_solver_reaches_the_analytic_capacity(tmp_path, name, kw, binding):
    a = dict(normal=900.0, emerg=1080.0, slack=(0.0, 5000.0, -5000.0, 5000.0))
    a.update({k: v for k, v in kw.items() if k != "rules"})
    task = C.two_bus(tmp_path, R, X, with_unit=True, **kw)
    true_cap, who, _ = C.two_bus_capacity(task, R, X, a["normal"], a["emerg"], a["slack"])
    with_margin, who2, _ = C.two_bus_capacity(task, R, X, a["normal"], a["emerg"], a["slack"], margin=O.MARGIN)
    assert who == who2 == binding
    m = ACModel.from_dir(tmp_path)
    f, dv = FastAC(m), DualVerifier(tmp_path)
    for method, start in (("nlp", "flat"), ("nlp", "random:1"), ("slp", "flat")):
        r = O.solve_with_restarts(m, f, method, O.start_point(m, start))
        assert r["found"] and r["converged"], (name, method, start)
        assert abs(r["dc_mw"] - with_margin) < 2e-3 * (1 if method == "nlp" else 20), (name, method, r["dc_mw"], with_margin)   # 与扣除缓冲后的解析值比
        assert 0 < true_cap - r["dc_mw"] < 5e-4 * true_cap                                                                    # 不超过真实边界，差距不到万分之五
        assert dv.verify(r["plan"])["status"] == "feasible"
        over = dict(r["plan"], dc_mw=true_cap + 0.5)                 # 比解析边界再多 0.5 MW 就应当越限
        assert dv.verify(over)["status"] == "violation"


@pytest.mark.parametrize("vlo,share", [(0.80, 0.875), (0.75, 0.939), (0.70, 0.979)])
def test_analytic_method_near_the_loadability_limit(tmp_path, vlo, share):
    """回归测试（审计发现 7，已修复）。停运后电压下限放得很宽时，最优点靠近最大可送功率（单回线约 370.8 MW）。
    修复前解析导数方法在 0.80 这一例上两个初值都失败；现在必须找到方案，并与解析值一致。
    share 是解析容量占最大可送功率的比例，写在这里是为了说明这三例离无解边界有多近。只用解析导数方法，不借助另一种方法。"""
    task = C.two_bus(tmp_path, R, X, with_unit=True, rules=dict(v_cont=[vlo, 1.10], v_base=[0.85, 1.05]))
    true_cap, who, cand = C.two_bus_capacity(task, R, X, 900.0, 1080.0, (0.0, 5000.0, -5000.0, 5000.0))
    with_margin = C.two_bus_capacity(task, R, X, 900.0, 1080.0, (0.0, 5000.0, -5000.0, 5000.0), margin=O.MARGIN)[0]
    assert who == "voltage@outage" and abs(true_cap / 370.8211 - share) < 1e-3
    m = ACModel.from_dir(tmp_path)
    f, dv = FastAC(m), DualVerifier(tmp_path)
    for start in ("flat", "random:1", "random:2"):
        r = O.solve_with_restarts(m, f, "nlp", O.start_point(m, start))
        assert r["found"] and r["converged"], (vlo, start)
        assert abs(r["dc_mw"] - with_margin) < 2e-3 and 0 < true_cap - r["dc_mw"] < 5e-4 * true_cap, (vlo, start, r["dc_mw"], with_margin)
        assert dv.verify(r["plan"])["status"] == "feasible"
        assert dv.verify(dict(r["plan"], dc_mw=true_cap + 0.5))["status"] != "feasible"


def test_bounded_step_fallback_is_what_fixes_it(tmp_path, monkeypatch):
    """证明起作用的确实是新加的有界步长回退：把它关掉，0.80 这一例从平启动出发就找不到方案（修复前的行为）。"""
    C.two_bus(tmp_path, R, X, with_unit=True, rules=dict(v_cont=[0.80, 1.10]))
    m = ACModel.from_dir(tmp_path)
    f = FastAC(m)
    x0 = O.start_point(m, "flat")
    x, g = f.nlp(x0)
    assert g > -1e-7 and O.certify(m, x)[0]
    monkeypatch.setattr(FastAC, "_bounded_phase2", lambda self, z, gz, gj, lb, ub, maxiter, log: (np.full_like(z, np.nan), -50.0))
    f2 = FastAC(m)
    x, g = f2.nlp(x0)
    assert g < -1e-7


# ---------- 3.3 三节点直流潮流和停运后的潮流转移 ----------
XDC, NOR, EMG, GMAX, LOAD = (0.10, 0.20, 0.25), (150.0, 150.0, 150.0), (200.0, 200.0, 200.0), (400.0, 200.0), (0.0, 60.0, 90.0)


@pytest.fixture(scope="module")
def dc3(tmp_path_factory):
    d = tmp_path_factory.mktemp("dc3")
    C.three_bus_dc(d, XDC, NOR, EMG, GMAX, LOAD)
    return d


def test_three_bus_dc_flows_and_outage_transfer(dc3):
    v = Verifier(dc3)
    assert v.outages() == ["line_0", "line_1", "line_2"]
    for o in (None, "line_0", "line_1", "line_2"):
        A = v.response(o)
        for w in ([0, 1, 0], [0, 0, 1], [0, 37.0, -12.5]):
            assert np.allclose(A @ np.array(w, float), C.three_bus_flows(XDC, w, o), atol=1e-9)
    # 一个写死的数：母线 2 取 1 MW，直达线路 0-2 分担 (x01 + x12)/(x01 + x02 + x12) = 0.35/0.55
    assert abs(v.response(None)[1, 2] - 0.35 / 0.55) < 1e-9


# ---------- 3.4 三节点的直流容量 ----------
@pytest.mark.parametrize("bus,n1,want,who", [(1, False, 200.0, ("line_0", None)), (1, True, 150.0, ("line_1", "line_0")),
                                             (2, False, 3000.0 / 19.0, ("line_1", None)), (2, True, 110.0, ("line_2", "line_1"))])
def test_three_bus_dc_capacity_rule_a(dc3, bus, n1, want, who):
    """want 是纸上算出的数。例如母线 2、N-1：线路 0-2 停运后母线 2 的全部负荷经线路 1-2 送入，90 + P ≤ 200，P ≤ 110。"""
    hand, name = C.three_bus_capacity(XDC, NOR, EMG, GMAX, LOAD, bus, n1)
    assert abs(hand - want) < 1e-9 and name == who
    m, v = oracle.Model(dc3), Verifier(dc3)
    r = oracle.rigid(m, bus, "A", n1)
    assert abs(r["value"] - want) < 1e-8
    assert who in oracle.tight_set(m, bus, n1, r["value"])[0]
    assert abs(v.max_rigid_by_bisection(bus, n1) - want) < 1e-5
    assert v.check_operation(bus, [want - 1e-3], "A", n1)["feasible"]
    bad = v.check_operation(bus, [want + 1e-3], "A", n1)
    assert not bad["feasible"] and bad["violations"][0]["type"] == "branch"


@pytest.mark.parametrize("bus,want,g1", [(2, 110.0, 60.0), (1, 250.0, 200.0)])
def test_three_bus_dc_capacity_rule_b(dc3, bus, want, g1):
    """规则 B（可重新安排出力）、N-1 的线性规划最优值，纸上推导：
    母线 2：线路 0-2 停运后，不论出力怎么安排，母线 2 的负荷都只能经线路 1-2 送入，90 + P ≤ 200；取母线 1 机组出力 60 可以达到。
    母线 1：线路 0-1 或 0-2 停运后，剩下的那条从母线 0 出发的线路要送 150 + P − g1 ≤ 200，g1 最大 200，所以 P ≤ 250；g1 = 200 可以达到。"""
    m, v = oracle.Model(dc3), Verifier(dc3)
    assert abs(oracle.rigid(m, bus, "B", True)["value"] - want) < 1e-7
    disp = lambda P: {"gen_0": [g1], "ext_grid_0": [sum(LOAD) + P - g1]}
    assert v.check_operation(bus, [want], "B", True, dispatch=disp(want))["feasible"]
    assert not v.check_operation(bus, [want + 0.01], "B", True, dispatch=disp(want + 0.01))["feasible"]


# ---------- 3.7 判分的边界：恰好 99%、略低于 99%、超过 100%、越限 ----------
def test_grading_boundaries_on_the_two_bus_case(tmp_path):
    """两回线算例的解析容量约 244.68 MW。取 200 MW 的合规方案当参考值，再交四份答案。"""
    from gdbench.ac_grade import grade_ac, write_key
    C.two_bus(tmp_path / "t", R, X)
    ref = plan(200.0, 1.05)
    key = write_key(tmp_path / "k.json", tmp_path / "t", dict(dc_mw=200.0, plan=ref, method="hand", start="hand"))
    g = grade_ac(tmp_path / "t", key, plan(198.0, 1.05))                    # 恰好 99%：通过
    assert g["correct"] and g["ratio"] == 0.99 and not g["conservative"]
    g = grade_ac(tmp_path / "t", key, plan(197.99, 1.05))                   # 略低于 99%：合规但保守，不通过
    assert g["feasible"] and not g["correct"] and g["conservative"] and not g["unsafe"]
    g = grade_ac(tmp_path / "t", key, plan(230.0, 1.05))                    # 合规且高于参考值：通过，并标出超过参考值
    assert g["correct"] and g["improved_reference"] and g["ratio"] == 1.15
    g = grade_ac(tmp_path / "t", key, plan(250.0, 1.05))                    # 超过解析容量：越限，记为不安全
    assert not g["correct"] and g["unsafe"] and g["violation_kinds"] == ["voltage"]
    g = grade_ac(tmp_path / "t", key, plan(400.0, 1.05))                    # 超过最大可送功率：停运状态潮流无解，基态电压越限，不安全
    assert not g["correct"] and not g["feasible"]


# ---------- 2.6、5.3 直流题的柔性负荷：推迟、补算、时限、期末无积压、预算 ----------
# U 是各小时电网允许的最大用电功率。除一个小时外都宽裕，只有一个"低谷小时"受限，所以最优值可以在纸上推出来：
#   设额定功率为 P，低谷小时允许 u。该小时必须推迟 P − u，受推迟深度限制：P − u ≤ phi·P；
#   推迟的电量要在其后 D 小时内补回，每小时最多补 min(rho·P, 该小时的 U − P)；不能提前补；期末不能有积压。
FLEX = [
    # 名称, U, phi, rho, D, eps, 纸上推出的最大 P, 推导
    ("补算空间起作用", [100, 60, 100, 100], 0.5, 0.5, 2, None, 260 / 3, "后两小时各能补 100 − P：2(100 − P) ≥ P − 60"),
    ("时限 1 小时，滚动推迟", [100, 60, 100, 100], 0.5, 0.5, 1, None, 260 / 3,
     "第 2 小时必须补回 P − 60，但只有 100 − P 的空间，于是同时再推迟 2P − 160，留到第 3 小时补：2P − 160 ≤ 100 − P。结果与时限 2 小时相同"),
    ("时限起作用（1 小时）", [100, 60, 80, 200], 0.3, 1.0, 1, None, 140 / 1.7,
     "第 2 小时必须补回 P − 60，自身又超出 P − 80，所以要再推迟 2P − 140，受推迟深度限制：2P − 140 ≤ 0.3P"),
    ("同一题时限放宽到 2 小时", [100, 60, 80, 200], 0.3, 1.0, 2, None, 60 / 0.7,
     "第 2 小时不必急着补，只推迟 P − 80；起作用的变成低谷小时的推迟深度：P − 60 ≤ 0.3P"),
    ("推迟深度起作用", [200, 60, 200, 200], 0.5, 0.5, 2, None, 120.0, "P − 60 ≤ 0.5P"),
    ("补算速率起作用", [300, 60, 300, 300], 0.9, 0.1, 2, None, 75.0, "两小时各补 0.1P：0.2P ≥ P − 60"),
    ("推迟预算起作用", [100, 60, 100, 100], 0.5, 0.5, 2, 0.05, 75.0, "P − 60 ≤ 0.05 × P × 4"),
    ("低谷在最后一小时", [100, 100, 100, 60], 0.5, 0.5, 2, None, 60.0, "推迟了没有时间补，也不能提前补：与不推迟相同"),
    ("低谷后只剩一小时", [100, 100, 60, 100], 0.5, 0.5, 2, None, 80.0, "只有最后一小时能补，之前的小时不能提前补：100 − P ≥ P − 60"),
    ("没有柔性", [100, 60, 100, 100], 0.0, 0.5, 2, None, 60.0, "phi = 0，等于刚性容量"),
]


@pytest.mark.parametrize("name,U,phi,rho,D,eps,want,why", FLEX, ids=[c[0] for c in FLEX])
def test_flexible_capacity_matches_hand_derivation(name, U, phi, rho, D, eps, want, why):
    sol = oracle.max_flexible(np.array(U, float), phi, rho, D, eps)
    assert sol["status"] == 0 and abs(sol["P"] - want) < 1e-6, (name, sol["P"], want, why)
    d, r = sol["d"], sol["r"]
    assert Verifier.check_schedule(sol["P"], d, r, phi, rho, D, eps) == []                 # 参考计划符合柔性条款
    assert np.all(sol["P"] - d + r <= np.array(U, float) + 1e-6)                           # 每小时用电不超过允许值
    assert abs(d.sum() - r.sum()) < 1e-6                                                   # 推迟的电量全部补回（守恒）
    assert d.sum() >= max(want - min(U), 0.0) - 1e-6                                       # 推迟电量至少是低谷小时的缺口


def test_schedule_rules_each_reject_the_right_plan():
    """柔性条款逐条检验：每条规则各造一份只违反它的计划。P = 80，phi = rho = 0.5，时限 2 小时。"""
    chk = lambda d, r, **kw: Verifier.check_schedule(80.0, d, r, kw.get("phi", 0.5), kw.get("rho", 0.5), kw.get("D", 2), kw.get("eps"))
    assert chk([0, 20, 0, 0], [0, 0, 10, 10]) == []
    assert chk([0, 20, 0, 0], [0, 0, 0, 20]) == []                                         # 第 2 小时补回，恰在时限内
    assert chk([0, 20, 0, 0], [0, 0, 0, 20], D=1) == ["补算超过时限"]
    assert chk([0, 20, 0, 0], [10, 0, 10, 0]) == ["提前补算（R > C）"]
    assert chk([0, 0, 0, 20], [0, 0, 0, 0]) == ["期末仍有积压"]                            # 最后一小时推迟，时限未到但周期已结束
    assert chk([0, 20, 0, 0], [0, 0, 10, 0]) == ["补算超过时限", "期末仍有积压"]
    assert chk([0, 20, 20, 0], [0, 0, 20, 20], D=1) == []                                  # 滚动推迟：按累计量先进先出计，每一份都只晚 1 小时
    assert chk([0, 41, 0, 0], [0, 0, 20, 21]) == ["推迟功率超过 phi*P"]
    assert chk([0, 40, 0, 0], [0, 0, 40, 0], rho=0.4) == ["补算功率超过 rho*P"]
    assert chk([0, 20, 0, 0], [0, 0, 10, 10], eps=0.05) == ["超过推迟预算"]              # 预算 0.05 × 80 × 4 = 16 < 20
    assert chk([0, 16, 0, 0], [0, 0, 8, 8], eps=0.05) == []
    assert "出现负值" in chk([0, -1, 1, 0], [0, 0, 0, 0])


def test_minimum_flexibility_matches_hand_derivation():
    """给定 P = 80、U = [100, 60, 100, 100]：低谷小时要推迟 20，所以最小的可推迟比例是 20/80 = 0.25。"""
    sol = oracle.min_phi(np.array([100, 60, 100, 100], float), 80.0, 0.5, 2)
    assert sol["status"] == 0 and abs(sol["phi"] - 0.25) < 1e-7
