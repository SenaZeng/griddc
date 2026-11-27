"""评测集的自动测试。重点是校验器：既要接受正确的方案，也要拒绝每一种违规的方案。
运行：pytest -q bench_tests
"""
import tempfile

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


# ---------- 判分 ----------
KEY = dict(truth=200.0, tol_rel=0.005, tol_abs=0.1, unsafe_direction="high",
           fingerprints={"E1_a": dict(value=260.0, distinct=True), "E1_b": dict(value=260.5, distinct=True),
                         "E4_x": dict(value=150.0, distinct=True), "E8_y": dict(value=150.2, distinct=True),
                         "E2_z": dict(value=200.0, distinct=False)})


def test_grade_numeric():
    assert grade.grade_numeric(200.9, KEY)["correct"]
    g = grade.grade_numeric(230.0, KEY)
    assert not g["correct"] and g["unsafe"] and g["fingerprint_match"] == "unknown"
    g = grade.grade_numeric(260.2, KEY)       # 同一类错误的两个变体同时命中，仍算唯一
    assert g["fingerprint_match"] == "unique" and g["suspected_error"] == "E1"
    g = grade.grade_numeric(150.1, KEY)       # 两类不同的错误同时命中，标为多重匹配
    assert g["fingerprint_match"] == "multiple" and g["conservative"]
    assert grade.grade_numeric("abc", KEY)["status"] == "no_answer"


def test_unsafe_direction_reversed_for_min_phi():
    key = dict(truth=0.10, tol_rel=0.005, tol_abs=0.002, unsafe_direction="low", fingerprints={})
    assert grade.grade_numeric(0.05, key)["unsafe"]          # 少签了柔性条款，不安全
    assert grade.grade_numeric(0.20, key)["conservative"]
    assert grade.grade_numeric(0.1015, key)["correct"]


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
