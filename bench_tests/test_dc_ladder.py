"""文档 21 的离线对照程序（gdbench/dc_ladder.py）在手算算例上的验收。预期值都是纸上算出的。"""
import json
import shutil

import numpy as np
import pandas as pd
import pytest

from gdbench import audit_cases as C
from gdbench import dc_ladder as D
from gdbench.ac_dc_capacity import dc_n1_capacity, dc_n1_solution
from gdbench.ac_dual import DualVerifier

XDC, NOR, EMG, GMAX, LOAD = (0.10, 0.20, 0.25), (150.0, 150.0, 150.0), (200.0, 200.0, 200.0), (400.0, 200.0), (0.0, 60.0, 90.0)


def three(tmp, bus, normal=NOR, emerg=EMG, load=LOAD):
    """三节点直流算例，改写成交流题目目录的文件名和列名（直流几档只读网络、限额和接入母线）。"""
    d = tmp / f"b{bus}"
    C.three_bus_dc(d, XDC, normal, emerg, GMAX, load)
    lim = pd.read_csv(d / "limits.csv").rename(columns=dict(normal_mw="normal_mva", emergency_mw="emergency_mva"))
    lim.to_csv(d / "limits_ac.csv", index=False)
    (d / "task_ac.json").write_text(json.dumps(dict(bus=bus)), encoding="utf-8")
    return d


@pytest.mark.parametrize("bus,n1,want,who", [(1, False, 200.0, ("line_0", "base")), (1, True, 150.0, ("line_1", "line_0")),
                                             (2, False, 3000.0 / 19.0, ("line_1", "base")), (2, True, 110.0, ("line_2", "line_1"))])
def test_rule_a_matches_hand_values(tmp_path, bus, n1, want, who):
    d = three(tmp_path, bus)
    hand, _ = C.three_bus_capacity(XDC, NOR, EMG, GMAX, LOAD, bus, n1)
    assert abs(hand - want) < 1e-9
    a, b = D.dc_a(d, n1=n1), D.dc_a_independent(d, n1=n1)
    assert a["case"] == b["case"] == "normal" and abs(a["dc_mw"] - want) < 1e-7 and abs(b["dc_mw"] - want) < 1e-7
    # N-1 的两例里有并列：例如母线 2，线路 0-2 停运后线路 1-2 满载，与线路 1-2 停运后线路 0-2 满载是同一个数。两种说法都对。
    assert a["binding"] in (who, who[::-1]) and b["binding"] in (who, who[::-1])
    g = a["p_mw"]                                             # 发电安排：按最大出力比例分担全部负荷
    tot = sum(LOAD) + want
    assert abs(g["ext_grid_0"] - tot * 400 / 600) < 1e-7 and abs(g["gen_0"] - tot * 200 / 600) < 1e-7


@pytest.mark.parametrize("bus,want", [(2, 110.0), (1, 250.0)])
def test_rule_b_and_n0_match_hand_values(tmp_path, bus, want):
    d = three(tmp_path, bus)
    assert abs(dc_n1_capacity(d) - want) < 1e-6 and abs(D.dc_b_independent(d)["dc_mw"] - want) < 1e-6
    s = dc_n1_solution(d)
    assert abs(sum(s["p_mw"].values()) - (sum(LOAD) + want)) < 1e-6          # 返回的发电安排满足功率平衡
    r = D.capacities(d)
    assert r["ok"], r["problems"]
    assert r["DC_A"]["dc_mw"] <= r["DC_B"]["dc_mw"] + 1e-9 <= r["DC_N0"]["dc_mw"] + 2e-9
    # 基态、自由调度（DC-N0）的纸上结果，母线 2。记母线 1 的净流出 w1 = 60 − g1，母线 2 的净流出 w2 = 90 + P：
    # 线路 0-2 的潮流是 (0.10·w1 + 0.35·w2)/0.55。g1 取上限 200 时 w1 = −140，由 ≤ 150 得 w2 ≤ 96.5/0.35，P = 1300/7 ≈ 185.71；
    # 这时线路 1-2 的潮流 (0.20·w2 − 0.10·w1)/0.55 ≈ 125.7，没有到限。
    if bus == 2:
        assert abs(r["DC_N0"]["dc_mw"] - 1300.0 / 7.0) < 1e-6


def test_rule_a_background_violation_can_be_relieved(tmp_path):
    """文档 21 第 5 节第 4 条的第二种情况：0 MW 时已越限，但加上负荷后反而回到限额内。
    纸上：0 MW 时规则 A 下母线 1 的净流出是 60 − 50 = 10，母线 2 是 90，线路 0-2 的潮流是 (0.10·10 + 0.35·90)/0.55 = 650/11 ≈ 59.09 MW。
    把它的正常限额定为 58，背景就越限。负荷接在母线 0 上：规则 A 让母线 1 的机组多出 P/3，这部分往母线 0 送，
    在线路 0-2 上形成反向潮流 (P/3)·0.10/0.55。650/11 − (P/3)·(2/11) ≤ 58 给出 P ≥ 18。"""
    f0 = C.three_bus_flows(XDC, [0 - 150 * 400 / 600, 60 - 150 * 200 / 600, 90], None)
    assert abs(f0[1] - 650.0 / 11.0) < 1e-9
    d = three(tmp_path, 0, normal=(150.0, 58.0, 150.0))
    a, b = D.dc_a(d, n1=False), D.dc_a_independent(d, n1=False)
    assert a["case"] == b["case"] == "background_violates"
    assert abs(a["range"][0] - 18.0) < 1e-7 and abs(b["range"][0] - 18.0) < 1e-7 and a["binding_lower"] == ("line_1", "base")
    assert a["dc_mw"] > a["range"][0]


def test_rule_a_no_feasible_capacity(tmp_path):
    d = three(tmp_path, 2, normal=(150.0, 58.0, 150.0))      # 负荷接在母线 2 上只会让线路 0-2 更重
    a, b = D.dc_a(d, n1=False), D.dc_a_independent(d, n1=False)
    assert a["case"] == b["case"] == "none" and a["dc_mw"] is None
    r = D.capacities(d)                                       # N-1 下 DC-B 仍有可行容量，DC-A 没有：这不违反包含关系
    assert r["DC_A"]["case"] == "none" and r["ok"], r["problems"]


def test_inclusion_check_reports_a_planted_inconsistency(tmp_path, monkeypatch):
    d = three(tmp_path, 2)
    monkeypatch.setattr(D, "dc_b_independent", lambda *a, **k: dict(dc_mw=123.0, outcome="optimal"))
    r = D.capacities(d)
    assert not r["ok"] and any("DC-B 两条路径不一致" in p for p in r["problems"])


# ---------- 问题二、问题三：两回线交流算例（带一台出力为 0 的机组），容量由解析式算出 ----------
R, X = 0.02, 0.20
ARGS = (900.0, 1080.0, (0.0, 5000.0, -5000.0, 5000.0))


@pytest.fixture(scope="module")
def ac2(tmp_path_factory):
    d = tmp_path_factory.mktemp("ac2") / "t"
    task = C.two_bus(d, R, X, with_unit=True)
    cap = C.two_bus_capacity(task, R, X, *ARGS)[0]
    ref = dict(dc_mw=0.5 * cap, p_mw={"gen_0": 0.0}, vm_pu={"ext_grid_0": 1.05, "gen_0": 1.05})
    dual = DualVerifier(d)
    assert dual.verify(ref)["status"] == "feasible"
    return d, dual, ref, cap


def test_question_two_completions(ac2):
    d, dual, ref, cap = ac2
    r = D.completions(d, dual, 0.6 * cap, dict(gen_0=0.0, ext_grid_0=0.6 * cap), ref)      # 一份"直流方案"：机组出力 0，平衡机承担全部
    assert set(r) == {"A_original_setpoints", "B_reference_setpoints"}
    b = r["B_reference_setpoints"]
    assert b["status"] == "feasible" and b["plan"]["vm_pu"] == ref["vm_pu"] and "ext_grid_0" not in b["plan"]["p_mw"]
    assert b["slack_p_extra"] > 0                              # 交流里平衡机要多承担网损
    assert r["A_original_setpoints"]["plan"]["vm_pu"] == {"gen_0": 1.0, "ext_grid_0": 1.0}      # 原始算例的设定值
    big = D.completions(d, dual, cap + 30, dict(gen_0=0.0, ext_grid_0=cap + 30), ref)
    assert big["B_reference_setpoints"]["status"] in ("violation", "unconfirmed") and big["A_original_setpoints"]["status"] in ("violation", "unconfirmed")


def test_question_three_fixed_capacity(ac2):
    d, dual, ref, cap = ac2
    ok = D.fixed_capacity(d, dual, cap - 1.0, ref, frozen_reference_mw=ref["dc_mw"])
    assert ok["found"] and ok["above_frozen_reference"] and abs(ok["plan"]["dc_mw"] - (cap - 1.0)) <= D.HOLD
    assert ok["tries"][-1]["plan"] == ok["plan"] and ok["tries"][-1]["dual"]["status"] == "feasible"          # 每次尝试的方案和校验结果都留下
    assert dual.verify(ok["plan"])["status"] == "feasible"
    low = D.fixed_capacity(d, dual, 0.3 * cap, ref, frozen_reference_mw=ref["dc_mw"])
    assert low["found"] and not low["above_frozen_reference"]             # 找到了，但没有超过冻结参考容量，不另记
    no = D.fixed_capacity(d, dual, cap + 20, ref, frozen_reference_mw=ref["dc_mw"])
    assert not no["found"] and len(no["tries"]) == len(D.Q3_STARTS) and "不是不可行的证明" in no["wording"]


def test_question_three_rejects_a_solver_that_does_not_hold_the_capacity(ac2, monkeypatch):
    """求解器返回的容量与指定的不一致时，这次尝试不算数，也不改写方案里的容量去凑。"""
    from gdbench.acnlp import FastAC
    d, dual, ref, cap = ac2
    real = FastAC.nlp

    def drift(self, x0, margin=0.001, maxiter=300, log=lambda s: None, fix_dc=None):
        x, g = real(self, x0, margin=margin, maxiter=maxiter, log=log, fix_dc=fix_dc)
        x = x.copy()
        x[0] -= 5.0                                           # 偷偷把容量降了 5 MW：这样的方案当然更容易合规
        return x, g
    monkeypatch.setattr(FastAC, "nlp", drift)
    r = D.fixed_capacity(d, dual, cap - 1.0, ref, frozen_reference_mw=ref["dc_mw"])
    assert not r["found"] and all(t["dual_status"] == "capacity_not_held" for t in r["tries"]) and abs(r["tries"][0]["returned_dc_mw"] - (cap - 6.0)) < 1e-6


def test_lp_failure_is_not_reported_as_infeasible(tmp_path, monkeypatch):
    """线性规划求解失败（例如迭代上限）与无可行解是两回事：前者要报出来，这个位置的结果不能用。"""
    from types import SimpleNamespace
    import gdbench.ac_dc_capacity as A
    d = three(tmp_path, 2)
    assert dc_n1_solution(d)["outcome"] == "optimal"
    monkeypatch.setattr(A, "linprog", lambda *a, **k: SimpleNamespace(status=1, x=None, message="iteration limit"))
    s = dc_n1_solution(d)
    assert s["outcome"] == "solver_failure" and np.isnan(s["dc_mw"]) and np.isnan(dc_n1_capacity(d))
    r = D.capacities(d)
    assert not r["ok"] and any("求解失败" in p for p in r["problems"])
    monkeypatch.setattr(A, "linprog", lambda *a, **k: SimpleNamespace(status=2, x=None, message="infeasible"))
    assert dc_n1_solution(d)["outcome"] == "infeasible"


def test_nonzero_unit_minimum_output_is_refused(tmp_path):
    d = three(tmp_path, 2)
    (d / "generators_ac.csv").write_text("unit_id,bus,role,p_min_mw,p_max_mw\ngen_0,1,voltage_controlled,50,200\next_grid_0,0,balancing,0,400\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="有功下限"):
        D.dc_a(d)
    (d / "generators_ac.csv").write_text("unit_id,bus,role,p_min_mw,p_max_mw\ngen_0,1,voltage_controlled,0,200\next_grid_0,0,balancing,0,400\n", encoding="utf-8")
    assert D.dc_a(d)["case"] == "normal"


def test_question_two_keeps_the_full_dual_output(ac2):
    d, dual, ref, cap = ac2
    big = D.completions(d, dual, cap + 30, dict(gen_0=0.0, ext_grid_0=cap + 30), ref)["B_reference_setpoints"]
    assert big["dual"]["violations"] and {"status_a", "status_b", "n_violations_a", "n_violations_b", "only_a", "only_b", "max_diff"} <= set(big["dual"])


def test_binding_constraints_and_timing_are_recorded(tmp_path):
    """文档 21 第 6 节：每一档保存起作用的约束和计算用时。母线 2、N-1 下 110 MW 的并列一例：两种停运各自让另一条线路满载。"""
    d = three(tmp_path, 2)
    r = D.capacities(d)
    for name in ("DC_A", "DC_B", "DC_N0"):
        assert r[name]["binding_all"], name
        assert all(abs(abs(b["flow_mw"]) - b["limit_mw"]) <= D.BIND for b in r[name]["binding_all"])
    got = {(b["branch"], b["state"]) for b in r["DC_A"]["binding_all"]}
    assert got == {("line_2", "line_1"), ("line_1", "line_2")}
    assert all(b["state"] == "base" for b in r["DC_N0"]["binding_all"])                    # DC-N0 只有基态
    assert set(r["seconds"]) == {"DC_A", "DC_A_independent", "DC_B", "DC_B_independent", "DC_N0", "DC_N0_independent"}


def test_tiny_negative_upper_end_is_reported_as_zero():
    r = D._report(0.0, -1e-12, dict(upper=("line_1", "base")), True)
    assert r["case"] == "normal" and r["dc_mw"] == 0.0 and r["range"] == [0.0, 0.0]
    assert D._report(0.0, -1e-3, {}, True)["case"] == "none"

