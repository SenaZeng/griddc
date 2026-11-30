"""把此前只在开发环境里算过的几项结果，在集群上重算一遍（文档 19 第 6 节）。

  1 容差带：参考解程序的缓冲取 0.001、0、−0.009 时的容量，以及两套校验器的判定（文档 18）
  2 直流 N-1 线性规划的容量（文档 15）
  3 工程假设的敏感性试算，母线 27（文档 16 第 1.6 节；这是试算，不是文档 17 的正式分析）
  4 安全距离：各份提交方案的一阶半径；越限方案回到域内的最小调整（文档 15）
  5 半定松弛的上界和满负荷时的松弛（文档 15、16）——需要 cvxpy，加 --sdp 才做；装不了就跳过并说明

1 至 4 只用 griddc 环境里已有的软件包。第 4 项要读 bench_out_ac/keys/ac01_submitted_plans.json（由 scripts/ac_collect_submitted.py 生成，
只含各次运行提交的 answer.json，不执行任何模型写的程序）；没有这个文件就只算参考方案。
结果写到 <输出目录>/repro.json。输出目录应放在不被 git 跟踪的 results/ac_*/ 下面。

用法：python scripts/ac_devonly_repro.py <输出目录> [--skip 3] [--sdp]
"""
import argparse
import json
import platform
import sys
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandapower as pp                                   # noqa: E402
from gdbench import ac_distance as D                      # noqa: E402
from gdbench import ac_oracle as O                        # noqa: E402
from gdbench.ac_dc_capacity import dc_n1_capacity         # noqa: E402
from gdbench.ac_dual import DualVerifier                  # noqa: E402
from gdbench.ac_instance import write_ac_instance         # noqa: E402
from gdbench.acnlp import FastAC                          # noqa: E402
from gdbench.acopt import ACModel                         # noqa: E402

BUS = 27
NOMINAL = 274.85237477724627        # 名义域边界上的容量（并列基准），只用作距离的归一化基准


def variant(rules=None, qmin0=False):
    d = tempfile.mkdtemp()
    write_ac_instance(d, BUS, rules or {})
    if qmin0:
        n = pp.from_json(d + "/network.json")
        for i in n.gen.index:
            if n.gen.min_q_mvar.at[i] > 0:
                n.gen.at[i, "min_q_mvar"] = 0.0
        pp.to_json(n, d + "/network.json")
        g = pd.read_csv(d + "/generators_ac.csv")
        g.loc[g.q_min_mvar > 0, "q_min_mvar"] = 0
        g.to_csv(d + "/generators_ac.csv", index=False)
    return d


def best_known(d, starts=("flat", "orig", "random:1")):
    m = ACModel.from_dir(d)
    f, best = FastAC(m), None
    for s in starts:
        r = O.solve_with_restarts(m, f, "nlp", O.start_point(m, s))
        if r["found"] and r["converged"] and (best is None or r["dc_mw"] > best["dc_mw"]):
            best = r
    if best is None:
        return None
    return dict(dc_mw=best["dc_mw"], status=DualVerifier(d).verify(best["plan"])["status"], plan=best["plan"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--skip", default="", help="跳过的项，如 3 或 3,4")
    ap.add_argument("--sdp", action="store_true")
    a = ap.parse_args()
    skip = set(a.skip.split(",")) if a.skip else set()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    import scipy
    res = dict(machine=platform.node(), versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, pandapower=pp.__version__))
    print(res, flush=True)
    d = variant()
    m = ACModel.from_dir(d)
    f, dv = FastAC(m), DualVerifier(d)
    x0 = O.start_point(m, "flat")

    if "1" not in skip:
        print("\n== 1 容差带（缓冲 → 容量，两套校验器的判定）", flush=True)
        res["band"] = []
        for mg in (0.001, 0.0, -0.005, -0.009):
            x, g = f.nlp(x0, margin=mg)
            st = dv.verify(m.unpack(x))["status"]
            res["band"].append(dict(margin=mg, dc_mw=float(x[0]), status=st))
            print(f"   缓冲 {mg:+.3f}：{x[0]:.4f} MW，{st}", flush=True)

    if "2" not in skip:
        print("\n== 2 直流 N-1 线性规划的容量", flush=True)
        res["dc_n1"] = float(dc_n1_capacity(d))
        print(f"   {res['dc_n1']:.1f} MW", flush=True)

    ref = best_known(d, starts=("flat",))
    print(f"\n   基准（缓冲 0.001，平启动）：{ref['dc_mw']:.4f} MW，{ref['status']}", flush=True)

    if "3" not in skip:
        print("\n== 3 敏感性试算（每次只改一项；解析导数方法三个初值取最大；两套校验器在改动后的规则下确认）", flush=True)
        cases = [("基准", {}, False), ("功率因数 0.97", {"pf": 0.97}, False), ("功率因数 0.99", {"pf": 0.99}, False), ("功率因数 1.00", {"pf": 1.0}, False),
                 ("事故后限额 1.1 倍", {"emerg_factor": 1.1}, False), ("事故后限额 1.0 倍", {"emerg_factor": 1.0}, False),
                 ("停运后电压 0.92 至 1.05", {"v_cont": [0.92, 1.05]}, False), ("两台机组的正无功下限改为 0", {}, True)]
        res["sensitivity"], base = [], None
        for name, rules, q0 in cases:
            t0 = time.time()
            b = best_known(variant(rules, q0))
            c = None if b is None else b["dc_mw"]
            base = c if name == "基准" else base
            res["sensitivity"].append(dict(case=name, dc_mw=c, status=None if b is None else b["status"]))
            print(f"   {name}：" + ("没有找到合规方案" if b is None else f"{c:.2f} MW（{100 * (c / base - 1):+.1f}%），{b['status']}") + f"，{time.time() - t0:.0f} 秒", flush=True)

    if "4" not in skip:
        print("\n== 4 安全距离", flush=True)
        xref = m.pack(ref["plan"])
        plans = {"参考方案": ref["plan"]}
        sub = ROOT / "bench_out_ac" / "keys" / "ac01_submitted_plans.json"
        if sub.exists():
            plans.update(json.loads(sub.read_text(encoding="utf-8")))
        else:
            print("   没有找到提交方案的汇总文件，只算参考方案", flush=True)
        res["distance"] = {}
        for k, p in plans.items():
            x = m.pack(p)
            r, v = D.radius(f, x, NOMINAL), dv.verify(p)
            row = dict(dc_mw=p["dc_mw"], status=v["status"], n_common=v.get("n_common"), radius=r["radius"], where=r["where"], state=r["state"])
            line = f"   {k}：{p['dc_mw']:.3f} MW，{v['status']}，一阶半径 {r['radius']:.2e}"
            if v["status"] != "feasible":
                for tag, fix in (("可改功率", False), ("不改功率", True)):
                    q = D.restore(f, x, xref, NOMINAL, fix_dc=fix)
                    info = {kk: vv for kk, vv in q.items() if kk != "x"}
                    if q.get("found"):
                        info["verified"] = dv.verify(m.unpack(q["x"]))["status"]
                    row["restore_" + ("fix_dc" if fix else "free")] = info
                    line += f"；回到域内（{tag}）：" + (f"距离 {q['distance']:.3f}，功率变化 {q.get('d_dc_mw', float('nan')):+.1f} MW，复核 {info['verified']}" if q.get("found") else "没有找到")
            res["distance"][k] = row
            print(line, flush=True)

    if a.sdp:
        print("\n== 5 半定松弛", flush=True)
        try:
            import cvxpy
            from gdbench import ac_relax as R
            print(f"   cvxpy {cvxpy.__version__}；已安装的求解器 {cvxpy.installed_solvers()}", flush=True)
            res["sdp"] = {}
            for name, states in (("只含基态", [None]), ("全部 36 个状态", None)):
                t0 = time.time()
                r = R.upper_bound(m, states=states, solver="SCS", opts=dict(eps=1e-5, max_iters=100000))
                res["sdp"][name] = {k: v for k, v in r.items() if isinstance(v, (int, float, str, type(None)))}
                print(f"   {name}：{res['sdp'][name]}，{time.time() - t0:.0f} 秒", flush=True)
            d1 = variant({"load_level": 1.0})
            r = R.upper_bound(ACModel.from_dir(d1), states=None, solver="SCS", opts=dict(eps=1e-5, max_iters=100000))
            res["sdp"]["满负荷，全部状态"] = {k: v for k, v in r.items() if isinstance(v, (int, float, str, type(None)))}
            print(f"   满负荷，全部状态：{res['sdp']['满负荷，全部状态']}", flush=True)
        except ImportError as e:
            print(f"   当前环境里没有 cvxpy（{e}），这一项跳过。半定松弛的结果仍然只在开发环境里算过。", flush=True)
            res["sdp"] = "skipped: no cvxpy"

    (out / "repro.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(f"\n结果已存到 {out / 'repro.json'}")


if __name__ == "__main__":
    main()
