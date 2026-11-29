"""基础审计第四关：39 节点算例上针对校验器的定向检查（文档 16 的 4.3），也是变异测试（4.4）用来"抓"改坏的校验器的测试之一。

思路：先取一份已知合规的方案，记下各状态下各支路两端的功率；然后只改题目文件里某一条支路的限额，
使它恰好低于该支路在某个指定状态下的功率。这样预期的越限清单可以事先算出来，校验器给出的清单必须与之完全相同。
检验第一套校验器时，预期清单由第二套的数值算出；反之亦然。
"""
import json
import os
import shutil
from pathlib import Path

import pandas as pd
import pytest

from gdbench import audit_cases as C
from gdbench.ac_dual import DualVerifier
from gdbench.ac_instance import write_ac_instance


@pytest.fixture(scope="module")
def d27(tmp_path_factory):
    d = tmp_path_factory.mktemp("kill27")
    write_ac_instance(d, 27)
    return d


@pytest.fixture(scope="module")
def plan27(d27):
    """一份已知合规的方案。变异测试脚本会事先用未改动的程序求好，经环境变量传入；平时现场求。"""
    f = os.environ.get("GDB_AUDIT_PLAN")
    if f:
        return json.loads(Path(f).read_text(encoding="utf-8"))
    from gdbench import ac_oracle as O
    from gdbench.acnlp import FastAC
    from gdbench.acopt import ACModel
    m = ACModel.from_dir(d27)
    return O.solve_with_restarts(m, FastAC(m), "nlp", O.start_point(m, "flat"))["plan"]


@pytest.fixture(scope="module")
def golden(d27, plan27):
    dv = DualVerifier(d27)
    ra, rb = dv.a.verify(plan27, keep=True, full_list=True), dv.b.verify(plan27, keep=True)
    return dict(dv=dv, a=ra, b=rb)


def test_reference_plan_is_feasible_and_both_agree(golden, plan27):
    assert golden["a"]["status"] == golden["b"]["status"] == "feasible"
    assert len(golden["a"]["quantities"]) == len(golden["b"]["quantities"]) == 36
    r = golden["dv"].verify(plan27)
    assert r["status"] == "feasible" and r["consistent"] and r["states"] == 36


def _with_limit(src, dst, branch, col, value):
    shutil.copytree(src, dst)
    t = pd.read_csv(dst / "limits_ac.csv")
    t.loc[t.branch_id == branch, col] = value
    t.to_csv(dst / "limits_ac.csv", index=False)
    return DualVerifier(dst)


def _expected(Q, branch, col, lim, tol=5e-4):
    return {(s, "branch", branch) for s, q in Q.items() if (s == "base") == (col == "normal_mva") and branch in q["branch"]
            and max(q["branch"][branch]) > lim * (1 + tol)}


def _got(r):
    return {(v["state"], v["kind"], v["where"]) for v in r["violations"]}


def test_every_single_state_is_checked(d27, plan27, golden, tmp_path):
    """对 36 个状态逐个构造：把某条支路的限额压到恰好低于它在该状态下的功率。预期清单必须包含该状态，
    且两套校验器给出的清单都与预期完全相同。能做到"只有这一个状态越限"的，另外计数。"""
    QA, QB = golden["a"]["quantities"], golden["b"]["quantities"]
    alone = 0
    for k, s in enumerate(QB):
        col = "normal_mva" if s == "base" else "emergency_mva"
        peers = [t for t in QB if (t == "base") == (s == "base")]
        gap = lambda b: max(QB[s]["branch"][b]) / max(max(QB[t]["branch"][b]) for t in peers if t != s and b in QB[t]["branch"]) if len(peers) > 1 else 2.0
        b = max(QB[s]["branch"], key=gap)
        lim = max(QB[s]["branch"][b]) / 1.004
        dv = _with_limit(d27, tmp_path / f"s{k}", b, col, lim)
        want_a, want_b = _expected(QB, b, col, lim), _expected(QA, b, col, lim)        # 交叉：用另一套的数值算预期
        assert (s, "branch", b) in want_a and want_a == want_b
        alone += len(want_a) == 1
        ra, rb = dv.a.verify(plan27, full_list=True), dv.b.verify(plan27)
        assert _got(ra) == want_a, (s, b)
        assert _got(rb) == want_b, (s, b)
    assert alone >= 15                                    # 至少 15 个状态做到了"只有这一个状态越限"（含基态）


def test_all_states_in_one_task(d27, plan27, golden, tmp_path):
    """上一项的快速版（变异测试用）：在同一份题目里给每个状态各压低一条支路的限额，一次校验覆盖全部 36 个状态。"""
    QA, QB = golden["a"]["quantities"], golden["b"]["quantities"]
    shutil.copytree(d27, tmp_path / "all")
    t = pd.read_csv(tmp_path / "all" / "limits_ac.csv").set_index("branch_id")
    used = set()
    for s in QB:
        if s == "base":
            continue
        b = max((x for x in QB[s]["branch"] if x not in used), key=lambda x: max(QB[s]["branch"][x]) / t.at[x, "emergency_mva"])
        used.add(b)
        t.at[b, "emergency_mva"] = min(t.at[b, "emergency_mva"], max(QB[s]["branch"][b]) / 1.004)
    b0 = max(QB["base"]["branch"], key=lambda x: max(QB["base"]["branch"][x]) / t.at[x, "normal_mva"])
    t.at[b0, "normal_mva"] = max(QB["base"]["branch"][b0]) / 1.004
    t.reset_index().to_csv(tmp_path / "all" / "limits_ac.csv", index=False)
    dv = DualVerifier(tmp_path / "all")

    def want(Q):
        out = set()
        for s, q in Q.items():
            col = "normal_mva" if s == "base" else "emergency_mva"
            out |= {(s, "branch", b) for b, ends in q["branch"].items() if max(ends) > t.at[b, col] * (1 + 5e-4)}
        return out

    wa, wb = want(QB), want(QA)
    assert wa == wb and {s for s, _, _ in wa} == set(QB)            # 36 个状态各至少有一项预期越限
    assert _got(dv.a.verify(plan27, full_list=True)) == wa
    assert _got(dv.b.verify(plan27)) == wb
    r = dv.verify(plan27)
    assert r["status"] == "violation" and r["n_common"] == len(wa) and not r["only_a"] and not r["only_b"]


@pytest.mark.parametrize("end", [0, 1])
def test_both_ends_of_a_branch_are_checked(d27, plan27, golden, tmp_path, end):
    """找一条两端功率差别最大的支路，把限额设在两端之间：只查一端的校验器会漏掉。end=0 首端大，end=1 末端大。"""
    Q = golden["b"]["quantities"]["base"]["branch"]
    b = max(Q, key=lambda x: Q[x][end] - Q[x][1 - end])
    hi, lo = Q[b][end], Q[b][1 - end]
    assert hi > lo * 1.01
    dv = _with_limit(d27, tmp_path / "e", b, "normal_mva", 0.5 * (hi + lo))
    for r in (dv.a.verify(plan27, full_list=True), dv.b.verify(plan27)):
        assert _got(r) == {("base", "branch", b)}


def test_nonconvergence_is_reported_as_unverified(tmp_path):
    """单回线、400 MW，超过最大可送功率（约 345 MW），潮流无解：两套都应报"无法验证"，合并判定为"无法确认"，绝不是合规。"""
    C.two_bus(tmp_path, 0.01, 0.10, n_lines=1, rules=dict(v_base=[0.5, 1.05]))
    dv = DualVerifier(tmp_path)
    p = dict(dc_mw=400.0, p_mw={}, vm_pu={"ext_grid_0": 1.05})
    ra, rb, r = dv.a.verify(p), dv.b.verify(p), dv.verify(p)
    assert ra["status"] == rb["status"] == "unverified" and ra["unverified"] == rb["unverified"] == ["base"]
    assert r["status"] == "unconfirmed" and not r["feasible"]


def test_input_range_edges(tmp_path):
    """方案本身的取值范围：数据中心功率不为负；电压设定值和机组有功在范围内（含容差）。"""
    C.two_bus(tmp_path, 0.01, 0.10, with_unit=True)
    dv = DualVerifier(tmp_path)
    ok = dict(dc_mw=10.0, p_mw={"gen_0": 0.0}, vm_pu={"ext_grid_0": 1.0, "gen_0": 1.0})
    edit = lambda **kw: {k: (dict(ok[k], **v) if isinstance(v, dict) else v) for k, v in dict(ok, **kw).items()}
    assert dv.verify(ok)["status"] == "feasible"
    assert dv.verify(edit(vm_pu={"ext_grid_0": 1.05 + 0.9e-4}))["status"] != "bad_input"
    for bad in (edit(dc_mw=-0.01), edit(vm_pu={"ext_grid_0": 1.05 + 1.1e-4}), edit(vm_pu={"gen_0": 0.95 - 1.1e-4}),
                edit(p_mw={"gen_0": 0.06}), edit(p_mw={"gen_0": -0.06}), edit(p_mw={"gen_0": 0.0, "gen_9": 1.0}), edit(vm_pu={"ext_grid_0": True})):
        assert dv.verify(bad)["status"] == "bad_input", bad
