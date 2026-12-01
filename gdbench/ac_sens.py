"""文档 17 的敏感性分析：一道正式题上每次只改一项工程假设，各求一次最佳已知可行容量。

  S0  基准：不重算，直接取该题冻结的参考方案和参考容量
  S1  数据中心功率因数 0.97、0.99、1.00
  S2  事故后支路限额倍数 1.1、1.0
  S3  停运后电压范围 0.92 至 1.05
  S4  机组的正无功下限改为 0

每个取值：解析导数方法四个初值（平启动、原始运行点、随机初值 1、基准方案），逐次线性规划平启动一次；每个结果在改动后的规则下
由两套校验器合并判定确认。包含关系落实为"把方案拿到较松的规则下复核并保留"（文档 17 第 4 节第 5 条）。
改动后的题目目录由正式题的文件复制后改写得到，保留题也适用（不重新生成电网数据）。不调用任何模型，不参与判分。
"""
import json
import shutil
from pathlib import Path

import numpy as np
import pandapower as pp
import pandas as pd

from . import ac_band as B
from . import ac_oracle as O
from .ac_dual import DualVerifier

CASES = (("S1_pf_0.97", dict(pf=0.97)), ("S1_pf_0.99", dict(pf=0.99)), ("S1_pf_1.00", dict(pf=1.0)),
         ("S2_emerg_1.1", dict(emerg_factor=1.1)), ("S2_emerg_1.0", dict(emerg_factor=1.0)),
         ("S3_vcont_0.92_1.05", dict(v_cont=[0.92, 1.05])), ("S4_qmin_0", dict(qmin0=True)))
LABEL = {"S1_pf_0.97": "功率因数 0.97", "S1_pf_0.99": "功率因数 0.99", "S1_pf_1.00": "功率因数 1.00", "S2_emerg_1.1": "事故后限额 1.1 倍",
         "S2_emerg_1.0": "事故后限额 1.0 倍", "S3_vcont_0.92_1.05": "停运后电压 0.92 至 1.05", "S4_qmin_0": "正无功下限改为 0"}
STARTS = (("nlp", "flat"), ("nlp", "orig"), ("nlp", "random:1"), ("nlp", "S0"), ("slp", "flat"))
TOL = 0.01                      # 包含关系检查允许的数值误差（MW）
BIND_V, BIND_P = 1e-4, 0.01     # 起作用的约束：电压距限额不超过 1e-4 标幺，功率类不超过 0.01
FILES = ("network.json", "generators_ac.csv", "limits_ac.csv", "task_ac.json")


def variant_dir(task_dir, out, change: dict) -> Path:
    """把题目文件复制到 out，按 change 改一项假设。每条规则在几个文件里都有记录，这里一并改，改完核对它们彼此一致。"""
    src, out = Path(task_dir), Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for f in FILES:
        shutil.copy(src / f, out / f)
    task = json.loads((out / "task_ac.json").read_text(encoding="utf-8"))
    for k in ("pf", "v_cont"):
        if k in change:
            task[k] = change[k]
    if "emerg_factor" in change:                                   # 参考解程序从 task_ac.json 读倍数，校验器从 limits_ac.csv 读事故后限额：两处都改
        task["emerg_factor"] = change["emerg_factor"]
        lim = pd.read_csv(out / "limits_ac.csv")
        lim["emergency_mva"] = (lim.normal_mva * change["emerg_factor"]).round(3)
        lim.to_csv(out / "limits_ac.csv", index=False)
    changed = []
    if change.get("qmin0"):                                        # 参考解程序从 network.json 读无功下限，校验器从 generators_ac.csv 读：两处都改
        n = pp.from_json(str(out / "network.json"))
        for i in n.gen.index:
            if n.gen.min_q_mvar.at[i] > 0:
                n.gen.at[i, "min_q_mvar"] = 0.0
        if n.ext_grid.min_q_mvar.iloc[0] > 0:
            n.ext_grid.loc[n.ext_grid.index[0], "min_q_mvar"] = 0.0
        pp.to_json(n, str(out / "network.json"))
        g = pd.read_csv(out / "generators_ac.csv")
        changed = [dict(unit_id=r.unit_id, bus=int(r.bus), matpower_bus=int(r.matpower_bus), role=r.role, q_min_mvar_before=float(r.q_min_mvar))
                   for r in g[g.q_min_mvar > 0].itertuples()]          # 实际改了哪几台，记下来（文档 17：原始算例里是 MATPOWER 编号 30、32 两台）
        g.loc[g.q_min_mvar > 0, "q_min_mvar"] = 0
        g.to_csv(out / "generators_ac.csv", index=False)
    (out / "variant_change.json").write_text(json.dumps(dict(change=change, units_changed=changed), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "task_ac.json").write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
    check_consistent(out)
    return out


def check_consistent(d):
    """同一条规则在几个文件里的记录必须一致，否则参考解程序和校验器看到的不是同一道题。"""
    d = Path(d)
    task, lim, g = json.loads((d / "task_ac.json").read_text(encoding="utf-8")), pd.read_csv(d / "limits_ac.csv"), pd.read_csv(d / "generators_ac.csv")
    n = pp.from_json(str(d / "network.json"))
    # rtol=0：只按写明的绝对误差比较（默认的相对误差在限额上千 MVA 时会放过超过 2e-3 的差别）
    if not np.allclose(lim.emergency_mva.values, lim.normal_mva.values * task["emerg_factor"], rtol=0, atol=2e-3):
        raise SystemExit(f"{d}：limits_ac.csv 的事故后限额与 task_ac.json 的倍数不一致")
    q_net = {f"gen_{i}": float(v) for i, v in n.gen.min_q_mvar.items()}          # 按机组编号对齐，不依赖文件里的排列顺序
    q_net.update({f"ext_grid_{i}": float(v) for i, v in n.ext_grid.min_q_mvar.items()})
    q_csv = {u: float(v) for u, v in zip(g.unit_id, g.q_min_mvar)}
    if len(q_csv) != len(g) or set(q_net) != set(q_csv) or any(abs(q_net[u] - q_csv[u]) > 1e-6 for u in q_net):
        raise SystemExit(f"{d}：network.json 与 generators_ac.csv 的机组无功下限不一致")


def binding(task_dir, dual, plan) -> dict:
    """在找到的方案里，哪几类约束接近或达到限额。监视量按两套校验器各自的潮流结果算余量；决策量（机组有功、电压设定值）直接对照上下界。"""
    c = B.confirm(task_dir, dual, plan)
    kinds = []
    for name, thr in (("voltage", BIND_V / B.SCALE_V), ("branch", BIND_P), ("unit_q", BIND_P), ("slack_q", BIND_P), ("slack_p", BIND_P)):
        m = min((c.get(side) or {}).get(name, {}).get("margin", np.inf) for side in ("by_kind_a", "by_kind_b"))
        if m <= thr:
            kinds.append(name)
    task, units = json.loads((Path(task_dir) / "task_ac.json").read_text(encoding="utf-8")), pd.read_csv(Path(task_dir) / "generators_ac.csv").set_index("unit_id")
    if any(min(v - task["v_set"][0], task["v_set"][1] - v) <= BIND_V for v in plan["vm_pu"].values()):
        kinds.append("voltage_setpoint")
    if any(min(p - units.at[u, "p_min_mw"], units.at[u, "p_max_mw"] - p) <= BIND_P for u, p in plan["p_mw"].items()):
        kinds.append("unit_p")
    over = sorted({name for side in ("by_kind_a", "by_kind_b") for name, v in (c.get(side) or {}).items() if v.get("margin", 0) < 0})
    # over：余量为负的种类，即方案在校验容差之内略超名义限额。它们也在 kinds 里，但不能说成"距限额不超过门槛"，要分开说明。
    return dict(kinds=kinds, over_nominal_kinds=over, margin=c["margin"], where=c["where"], by_kind_a=c.get("by_kind_a"), by_kind_b=c.get("by_kind_b"), dual=c["dual"])


def solve_case(vdir, s0_plan, workers=1, log=lambda s: None) -> dict:
    """一个取值的五次求解。返回各次的状态，以及在改动后规则下经确认的候选方案。"""
    from .acnlp import FastAC
    from .acopt import ACModel
    m = ACModel.from_dir(vdir)
    m.workers = workers
    fast, dual, runs, cands = FastAC(m), DualVerifier(vdir), [], []
    for method, start in STARTS:
        try:
            x0 = m.pack(s0_plan) if start == "S0" else O.start_point(m, start)
            r = O.solve_with_restarts(m, fast, method, x0)
        except Exception as e:
            runs.append(dict(method=method, start=start, found=False, converged=False, error=repr(e)))
            log(f"      {method} {start}：求解出错 {e!r}")
            continue
        if r["found"] and not (np.isfinite(float(r["dc_mw"])) and abs(float(r["plan"]["dc_mw"]) - float(r["dc_mw"])) <= 1e-9):
            runs.append(dict(method=method, start=start, found=False, converged=False, error="求解器返回的容量与方案里的数据中心功率不一致"))
            continue
        st = dual.verify(r["plan"])["status"] if r["found"] else None
        runs.append(dict(method=method, start=start, found=r["found"], converged=r["converged"], restarts=r.get("restarts"), dc_mw=r.get("dc_mw"), dual_status=st))
        log(f"      {method} {start}：找到 {r['found']}，达到停止条件 {r['converged']}，容量 {r.get('dc_mw')}，合并判定 {st}")
        if r["found"] and st == "feasible":
            cands.append(dict(dc_mw=float(r["dc_mw"]), plan=r["plan"], source=f"{method}:{start}"))
    return dict(runs=runs, candidates=cands)


def sensitivity(task_dir, reference_plan, frozen_reference_mw, work_dir, workers=1, log=lambda s: None) -> dict:
    """一道题的全部七个取值。work_dir 用来放改动后的题目目录（保留题时必须在不公开目录里）。"""
    work, problems, notes, solved, dirs = Path(work_dir), [], [], {}, {}
    try:                                                           # 百分比的分母是冻结参考容量：必须是有限正数，并且就是基准方案自己的容量
        f0, p0 = float(frozen_reference_mw), float(reference_plan["dc_mw"])
    except (KeyError, TypeError, ValueError):
        raise SystemExit("冻结参考容量或基准方案里的数据中心功率缺失或不是数，停止")
    if not (np.isfinite(f0) and np.isfinite(p0) and f0 > 0 and abs(f0 - p0) <= 1e-9):
        raise SystemExit("冻结参考容量不是有限正数，或与基准方案里的数据中心功率不一致，停止")
    base_dual = DualVerifier(task_dir)
    if base_dual.verify(reference_plan)["status"] != "feasible":
        raise SystemExit("基准方案在主实验规则下没有通过合并判定，停止")
    for name, change in CASES:
        log(f"   {LABEL[name]}")
        dirs[name] = variant_dir(task_dir, work / name, change)
        solved[name] = solve_case(dirs[name], reference_plan, workers, log)
    duals = {name: DualVerifier(dirs[name]) for name in dirs}

    def carry(plan_src, into, what):
        """把在较紧规则下找到的方案拿到较松的规则下复核；合规就纳入候选。不合规不应出现，出现了记为问题。"""
        for c in solved[plan_src]["candidates"] if plan_src else [dict(dc_mw=float(reference_plan["dc_mw"]), plan=reference_plan, source="S0")]:
            dual = base_dual if into is None else duals[into]
            ok = dual.verify(c["plan"])["status"] == "feasible"
            c.setdefault("rechecked", []).append(dict(under=into or "基准规则", feasible=ok))        # 跨规则复核的结果随候选方案一起保存
            if ok:
                if into is not None:
                    solved[into]["candidates"].append(dict(c, source=f"{c['source']}（来自 {plan_src or 'S0'}，复核后保留）", rechecked=[]))
            else:
                problems.append(f"{what}：复核不合规（方案来自 {plan_src or 'S0'} 的 {c['source']}）。这不应出现，先查程序。")
    carry(None, "S4_qmin_0", "基准方案在 S4 规则下")                      # S4 直接保留基准方案
    carry("S2_emerg_1.0", "S2_emerg_1.1", "S2(1.0) 的方案在 S2(1.1) 规则下")
    for name in ("S2_emerg_1.1", "S3_vcont_0.92_1.05"):
        carry(name, None, f"{LABEL[name]} 的方案在基准规则下")
    out = {}
    for name, _ in CASES:
        cs = solved[name]["candidates"]
        best = max(cs, key=lambda c: c["dc_mw"]) if cs else None
        own = [r["dc_mw"] for r in solved[name]["runs"] if r.get("dual_status") == "feasible"]
        n_err = sum(1 for r in solved[name]["runs"] if r.get("error"))
        # 三种情况分开：找到了；求解正常但没有找到；五次求解全部出错（程序或环境异常，不能说成"没有找到"）
        state = "found" if best is not None else "solver_error" if n_err == len(STARTS) else "not_found"
        row = dict(label=LABEL[name], found=best is not None, state=state, n_solver_errors=n_err, runs=solved[name]["runs"], candidates=cs,
                   units_changed=json.loads((dirs[name] / "variant_change.json").read_text(encoding="utf-8"))["units_changed"],
                   wording=dict(not_found="没有找到合规方案（不是不可行的证明）", solver_error="五次求解全部出错：计算异常，结果待核查（不是没有找到合规方案）",
                                found="")[state] or f"最佳已知可行容量为 {best['dc_mw']:.4f} MW")
        if state == "solver_error":
            problems.append(f"{LABEL[name]}：五次求解全部出错，属于计算异常，先查程序和环境")
        elif n_err:
            notes.append(f"{LABEL[name]}：{n_err} 次求解出错，其余正常；出错的各次见 runs")
        if best is not None and not any(r.get("converged") and r.get("dual_status") == "feasible" for r in solved[name]["runs"]):
            notes.append(f"{LABEL[name]}：没有一次求解达到重启的停止条件，报告值只是已确认合规的方案里最高的，不能说成稳定收敛的结果")
        if best is not None:
            b = binding(dirs[name], duals[name], best["plan"])
            row.update(dc_mw=best["dc_mw"], change_rel=best["dc_mw"] / frozen_reference_mw - 1, plan=best["plan"], source=best["source"],
                       binding_kinds=b["kinds"], over_nominal_kinds=b["over_nominal_kinds"], min_margin=b["margin"], where=b["where"], by_kind_a=b["by_kind_a"], by_kind_b=b["by_kind_b"], dual=b["dual"],
                       solver_best_mw=max(own) if own else None)
        out[name] = row
    f = frozen_reference_mw
    s4 = out["S4_qmin_0"]
    if s4["found"] and (s4["solver_best_mw"] is None or s4["solver_best_mw"] < f - TOL):
        notes.append("S4：求解器自己给出的结果低于基准容量，属于求解质量问题；报告值按规定取保留的基准方案")
    if not s4["found"] or s4["dc_mw"] < f - TOL:
        problems.append("S4 的容量低于基准：保留基准方案之后不应出现")
    a, b = out["S2_emerg_1.0"], out["S2_emerg_1.1"]
    if a["found"] and (not b["found"] or a["dc_mw"] > b["dc_mw"] + TOL):
        problems.append("S2(1.0) 的容量高于 S2(1.1)：候选保留之后不应出现")
    better = []
    for name in ("S2_emerg_1.1", "S2_emerg_1.0", "S3_vcont_0.92_1.05"):
        if out[name]["found"] and out[name]["dc_mw"] > f + TOL:
            notes.append(f"{LABEL[name]}：约束收紧后找到的方案容量高于冻结参考值，记为\"最佳已知可行解高于冻结参考值\"；不修改冻结参考值和判分")
            seen = {json.dumps(b["plan"], sort_keys=True) for b in better}
            for c in sorted(solved[name]["candidates"], key=lambda c: -c["dc_mw"]):      # 高于冻结参考值的候选全部留下，不只留最高的一个：
                if c["dc_mw"] > f + TOL and json.dumps(c["plan"], sort_keys=True) not in seen:   # 汇总时逐个按名义约束确认，最高的没通过时较小的仍可能通过
                    seen.add(json.dumps(c["plan"], sort_keys=True))
                    better.append(dict(case=name, dc_mw=c["dc_mw"], plan=c["plan"], source=c["source"]))
    return dict(frozen_reference_mw=float(f), cases=out, problems=problems, notes=notes, better_than_frozen=better, ok=not problems)
