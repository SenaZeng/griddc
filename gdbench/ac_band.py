"""文档 22 的容差带：缓冲取 +0.001、0、−0.005、−0.009 四档时，最佳已知可行容量各是多少。

+0.001 档不重算，直接取冻结的参考方案。其余三档用解析导数方法从两个初值（冻结的参考方案、平启动）求解。
每个方案要过两项确认才算该档的有效候选：
  标准接受条件  两套校验器按主实验规则和标准容差合并判定为合规；
  档位条件      按两套校验器各自算出的潮流结果逐项核对实际余量，确认满足该档的缓冲要求。
较紧档位的有效候选一律纳入较松档位的候选，所以四档的容量随缓冲放宽而不减。

不调用任何模型，不参与判分，不修改冻结的参考容量。
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import ac_oracle as O

LEVELS = (0.001, 0.0, -0.005, -0.009)
SCALE_V, SCALE_P = 0.01, 1.0          # 归一用的单位，与参考解程序相同：电压 0.01 标幺，功率类 1（MW、Mvar、MVA）
EPS = 1e-4                            # 档位条件允许的数值误差（归一后）：电压 1e-6 标幺，功率类 1e-4；是最小档距的十分之一
FLAG = 0.005                          # 相对带宽达到这个数的题单独标出


def _limits(task_dir):
    """限额直接从题目文件读，不经过参考解程序。"""
    d = Path(task_dir)
    task = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
    lim = pd.read_csv(d / "limits_ac.csv").set_index("branch_id")
    units = pd.read_csv(d / "generators_ac.csv").set_index("unit_id")
    return task, lim, units


def level_margin(task_dir, quantities: dict) -> dict:
    """一套校验器算出的各状态物理量 → 归一后的最小余量，以及它出现在哪里。"""
    task, lim, units = _limits(task_dir)
    slack = [u for u in units.index if units.at[u, "role"] == "balancing"][0]
    worst, where, kinds = np.inf, None, {}

    def see(x, tag):
        nonlocal worst, where
        if x < kinds.get(tag[1], (np.inf, None))[0]:
            kinds[tag[1]] = (float(x), tag)
        if x < worst:
            worst, where = float(x), tag
    for st, q in quantities.items():
        lo, hi = task["v_base"] if st == "base" else task["v_cont"]
        col = "normal_mva" if st == "base" else "emergency_mva"
        for b, v in q["vm"].items():
            see(min(v - lo, hi - v) / SCALE_V, (st, "voltage", b))
        for b, ends in q["branch"].items():
            see((lim.at[b, col] - max(ends)) / SCALE_P, (st, "branch", b))
        for u, x in q["unit_q"].items():
            see(min(x - units.at[u, "q_min_mvar"], units.at[u, "q_max_mvar"] - x) / SCALE_P, (st, "unit_q", u))
        see(min(q["slack_q"] - units.at[slack, "q_min_mvar"], units.at[slack, "q_max_mvar"] - q["slack_q"]) / SCALE_P, (st, "slack_q", slack))
        see(min(q["slack_p"] - units.at[slack, "p_min_mw"], units.at[slack, "p_max_mw"] - q["slack_p"]) / SCALE_P, (st, "slack_p", slack))
    return dict(margin=worst, where=where, by_kind={k: dict(margin=v[0], where=v[1]) for k, v in kinds.items()})      # 各类约束各自的最小余量


def confirm(task_dir, dual, plan) -> dict:
    """两项确认用到的全部信息：合并判定的结论，以及两套校验器各自的最小余量（取较小者）。"""
    r = dual.verify(plan)
    out = dict(status=r["status"], standard_ok=r["status"] == "feasible", margin=None, where=None, dual=r)       # dual：合并判定的完整输出
    if r["status"] == "bad_input":
        return out
    qa, qb = dual.a.verify(plan, "full", keep=True)["quantities"], dual.b.verify(plan, "full", keep=True)["quantities"]
    ma, mb = level_margin(task_dir, qa), level_margin(task_dir, qb)
    complete = len(qa) == len(dual.a.outages) and len(qb) == len(dual.a.outages)      # 有状态潮流不收敛时不能确认档位条件
    worse = ma if ma["margin"] <= mb["margin"] else mb
    out.update(margin=worse["margin"] if complete else None, where=worse["where"], margin_a=ma["margin"], margin_b=mb["margin"], all_states_solved=complete,
               by_kind_a=ma["by_kind"], by_kind_b=mb["by_kind"])
    return out


def level_ok(c: dict, level: float) -> bool:
    return bool(c["standard_ok"] and c["margin"] is not None and c["margin"] >= level - EPS)


def _solve(m, fast, task_dir, dual, level, x0, log):
    """一个初值：求解后重启，规则同文档 14（从已确认的最好方案出发；连续两次提高都小于门槛就停）。确认用本档的两项条件。"""
    best, hist, small, converged, seen = None, [], 0, False, []
    for r in range(O.MAX_RESTART + 1):
        try:
            x = fast.nlp(x0 if best is None else best["x"], margin=level)[0]
        except Exception as e:
            hist.append(dict(round=r, outcome=f"solver_error: {e!r}"))
            break
        plan = m.unpack(x)
        c = confirm(task_dir, dual, plan)
        ok = level_ok(c, level)
        seen.append(dict(dc=float(x[0]), plan=plan, confirm=c, round=r))        # 每个检查过的方案都留下，不论是否满足本档条件、是不是这个初值下最好的
        if ok and (best is None or x[0] > best["dc"] + 1e-9):
            gain = float(x[0] - best["dc"]) if best else float("inf")
            best, outcome = dict(x=np.array(x, float), dc=float(x[0]), plan=plan, confirm=c), "improved"
        else:
            gain, outcome = 0.0, ("no_gain" if ok else ("not_standard" if not c["standard_ok"] else "not_level"))
        hist.append(dict(round=r, outcome=outcome, dc=float(x[0]), status=c["status"], margin=c["margin"]))
        log(f"   缓冲 {level:+.3f} 第 {r} 次：{outcome}，容量 {x[0]:.4f}，合并判定 {c['status']}，最小余量 {c['margin']}")
        if best is None:
            break
        if r >= 1:
            small = small + 1 if gain < O.stop_threshold(best["dc"]) else 0
            if small >= 2:
                converged = True
                break
    return dict(found=best is not None, converged=converged, solver_dc=hist[-1].get("dc") if hist else None, history=hist, best=best, seen=seen)


def band(task_dir, dual, reference_plan, frozen_reference_mw, log=lambda s: None) -> dict:
    from .acnlp import FastAC
    from .acopt import ACModel
    m = ACModel.from_dir(task_dir)
    fast = FastAC(m)
    ref_c = confirm(task_dir, dual, reference_plan)
    pool = [dict(dc=float(reference_plan["dc_mw"]), plan=reference_plan, confirm=ref_c, source=("frozen_reference", None))]
    levels, notes = [], []
    everything = [dict(dc=float(reference_plan["dc_mw"]), plan=reference_plan, confirm=ref_c, source=("frozen_reference", None), round=None)]
    # everything：检查过的全部方案（冻结的参考方案，加每一档、每个初值、每一次求解的结果）。四档的取值只用 pool（各初值下满足本档条件的最好方案，
    # 按档位顺序累积）；补充的两个量（实际满足名义约束的最大容量、标准校验容差下的最大接受容量）用 everything，这样不会漏掉中间结果。
    if not level_ok(ref_c, LEVELS[0]):
        notes.append(f"冻结的参考方案不满足 +0.001 档的档位条件（合并判定 {ref_c['status']}，最小余量 {ref_c['margin']}）；冻结参考容量不变")
    for lv in LEVELS:
        runs = []
        if lv != LEVELS[0]:
            for start in ("reference", "flat"):
                x0 = m.pack(reference_plan) if start == "reference" else O.start_point(m, "flat")
                r = _solve(m, fast, task_dir, dual, lv, x0, log)
                runs.append(dict(start=start, found=r["found"], converged=r["converged"], solver_dc=r["solver_dc"], history=r["history"]))
                if r["found"]:
                    pool.append(dict(dc=r["best"]["dc"], plan=r["best"]["plan"], confirm=r["best"]["confirm"], source=(lv, start)))
                everything += [dict(s, source=(lv, start)) for s in r.get("seen", [])]
        valid = [c for c in pool if level_ok(c["confirm"], lv)]
        b = max(valid, key=lambda c: c["dc"]) if valid else None
        own = [r["solver_dc"] for r in runs if r["solver_dc"] is not None]
        if b is not None and levels and levels[-1]["dc_mw"] is not None and own and max(own) < levels[-1]["dc_mw"] - 1e-6:
            notes.append(f"缓冲 {lv:+.3f}：求解器自己给出的容量 {max(own):.4f} 低于更紧一档的 {levels[-1]['dc_mw']:.4f}，属于求解质量问题，该档按候选保留取值")
        levels.append(dict(level=lv, dc_mw=None if b is None else b["dc"], plan=None if b is None else b["plan"], source=None if b is None else list(b["source"]),
                           status=None if b is None else b["confirm"]["status"], margin=None if b is None else b["confirm"]["margin"],
                           where=None if b is None else b["confirm"]["where"], confirm=None if b is None else b["confirm"], runs=runs))
    dcs = [x["dc_mw"] for x in levels]
    width = None if dcs[0] is None or dcs[-1] is None else dcs[-1] - dcs[0]
    rel = None if width is None else width / frozen_reference_mw
    standard = [c for c in everything if c["confirm"]["standard_ok"]]
    nominal = [c for c in everything if level_ok(c["confirm"], 0.0)]              # 检查过的全部方案里实际满足名义约束的，不论是在哪一档、哪一次求出的
    top = lambda cs: max(cs, key=lambda c: c["dc"]) if cs else None
    acc, nom = top(standard), top(nominal)
    return dict(levels=levels, frozen_reference_mw=float(frozen_reference_mw),
                best_known_nominal_mw=dcs[1],                                                # 名义约束下的最佳已知可行容量（0.000 档，按档位顺序算出的结果，不事后改）
                best_known_nominal_any_mw=None if nom is None else nom["dc"],                 # 补充记录：全部求解里实际满足名义约束的最大容量（可能出自更松的档位）
                best_known_nominal_any=None if nom is None else dict(plan=nom["plan"], source=list(nom["source"]), margin=nom["confirm"]["margin"]),
                best_known_accepted_mw=None if acc is None else acc["dc"],                    # 标准校验容差下的最佳已知接受容量（含不满足档位条件、但通过标准校验的方案）
                best_known_accepted=None if acc is None else dict(plan=acc["plan"], source=list(acc["source"]), margin=acc["confirm"]["margin"]),
                n_standard_only=sum(1 for c in everything if c["confirm"]["standard_ok"] and c["source"][0] != "frozen_reference" and not level_ok(c["confirm"], c["source"][0])),
                candidates=[dict(dc_mw=c["dc"], source=list(c["source"]), round=c["round"], status=c["confirm"]["status"], margin=c["confirm"]["margin"],
                                 where=c["confirm"]["where"], plan=c["plan"]) for c in everything],        # 检查过的全部方案
                width_mw=width, width_rel=rel, flagged=bool(rel is not None and rel >= FLAG),
                monotone=all(a is not None and b is not None and b >= a - 1e-9 for a, b in zip(dcs, dcs[1:])), notes=notes)
