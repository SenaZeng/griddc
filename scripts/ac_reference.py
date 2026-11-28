"""交流题参考解：对一个题目目录求数据中心最大功率（或在功率为零时求一份合规方案），并用独立校验器复核。

用法：
  python scripts/ac_reference.py <题目目录> --mode zero            # 关卡乙：不接数据中心时的合规方案
  python scripts/ac_reference.py <题目目录> --mode max             # 完整交流约束下的最大功率
  python scripts/ac_reference.py <题目目录> --mode max --relax     # 对照：放开电压和无功运行限额
  选项 --start file|flat|random:<种子> 选择初值；--out 指定结果文件。
放开限额的结果不经过校验器（校验器只认完整规则），只用作对照。
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gdbench.acopt import ACModel          # noqa: E402
from gdbench.ac_verifier import ACVerifier  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("task_dir")
ap.add_argument("--mode", choices=["zero", "max"], default="max")
ap.add_argument("--relax", nargs="?", const="vq", choices=["vq", "v", "q"], help="对照用：放开电压和无功（vq）、只放开电压（v）、只放开无功（q）")
ap.add_argument("--method", choices=["slp", "sqp"], default="slp", help="slp：逐次线性规划；sqp：序列二次规划（第二种办法）")
ap.add_argument("--start", default="file")
ap.add_argument("--iters", type=int, default=40)
ap.add_argument("--bus", type=int)
ap.add_argument("--out")
a = ap.parse_args()

if a.out and Path(a.out).exists():
    Path(a.out).unlink()                     # 先删掉旧结果，避免本次失败时读到上一次留下的文件
m = ACModel.from_dir(a.task_dir, bus=a.bus, relax_vq=a.relax == "vq", relax_v=a.relax == "v", relax_q=a.relax == "q")
VMODE = {None: "full", "vq": "relaxed_vq", "v": "relaxed_v", "q": "relaxed_q"}[a.relax]
x0 = m.x0()
if a.start == "flat":
    x0[1 + m.ng:] = 1.0
elif a.start.startswith("random"):
    rng = np.random.default_rng(int(a.start.split(":")[1]))
    x0[1:1 + m.ng] = (m.ub[1:1 + m.ng] * rng.uniform(0.5, 1.0, m.ng))
    x0[1 + m.ng:] = rng.uniform(m.lb[-1], m.ub[-1], m.ng + 1)
t0 = time.time()
log = lambda s: print(s, flush=True)
log(f"题目目录 {a.task_dir}，接入母线 {m.bus}，模式 {a.mode}，校验规则 {VMODE}，办法 {a.method}，初值 {a.start}")
note = ""
if a.method == "sqp" and a.mode == "max":
    best, note = m.sqp(x0, log=log)
    last = x0 if best is None else best[0]
else:
    best, last = m.slp(x0, iters=a.iters, log=log, fix_dc=0.0 if a.mode == "zero" else None)
res = dict(task_dir=str(a.task_dir), bus=m.bus, mode=a.mode, relax=a.relax, verify_mode=VMODE, method=a.method, solver_note=note, start=a.start,
           seconds=round(time.time() - t0, 1), power_flows=m.runs)
if best is None:
    w, det, failed = m.violations(last)
    res.update(found=False, last_worst=w, last_violations=[d[:5] for d in det[:10]])
    log(f"没有找到合规方案。最后一点的最坏越限 {w:.3f}")
else:
    plan = m.unpack(best[0])
    res.update(found=True, dc_mw=plan["dc_mw"], plan=plan, margin=-best[1])
    w, det, failed = m.violations(best[0])
    # 离限额最近的几项，用来判断是什么在限制容量
    near = []
    lab = m.labels()
    for o in m.outages:
        y = m.evaluate(best[0], o)
        lo, hi = m.bounds(o)
        gap = np.minimum(y - lo, hi - y) / m._scale()
        for k in np.argsort(gap)[:3]:
            near.append((float(gap[k]), "base" if o is None else f"{o[0]}_{o[1]}", lab[k], float(y[k]), float(lo[k]), float(hi[k])))
    res["binding"] = [list(n) for n in sorted(near)[:12]]
    v = ACVerifier(a.task_dir)              # 对照计算也要经独立校验器确认，只是按相应的放宽规则
    if a.bus is not None:
        v.task["bus"] = a.bus
    vr = v.verify(plan, mode=VMODE)
    res["verifier"] = dict(status=vr["status"], mode=VMODE, n_violations=vr["n_violations"], unverified=vr["unverified"])
    log(f"数据中心 {plan['dc_mw']:.3f} MW；独立校验器（{VMODE}）：{vr['status']}")
    for n in res["binding"][:6]:
        log(f"   离限额 {n[0]:7.3f}  {n[1]:10s} {n[2]:16s} 值 {n[3]:9.4f}  范围 {n[4]:g} 到 {n[5]:g}")
log(f"用时 {res['seconds']} 秒，潮流 {res['power_flows']} 次")
if a.out:
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
