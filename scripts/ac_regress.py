"""参考解程序的回归验收（文档 13 第 2 节）：在一道题上跑两种方法、五个初值，再按验收规则汇总。

用法： python scripts/ac_regress.py <题目目录> <输出目录> [--workers 4] [--methods nlp slp] [--min-dc 274.80]
每个（方法，初值）的结果单独存成一个文件，已有的跳过，可以中断后接着跑。
slp 用完整潮流的有限差分，较慢；--workers 让各停运情形分给多个进程。
"""
import argparse
import json
import time
from pathlib import Path

from gdbench import ac_oracle as O
from gdbench.ac_dual import DualVerifier

ap = argparse.ArgumentParser()
ap.add_argument("task_dir")
ap.add_argument("out")
ap.add_argument("--workers", type=int, default=1)
ap.add_argument("--methods", nargs="+", default=["nlp", "slp"])
ap.add_argument("--min-dc", type=float, default=None, help="回归门槛（MW）。AC01 为 274.80")
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
dual = DualVerifier(a.task_dir)
results = []
for method in a.methods:
    for start in O.STARTS:
        f = out / f"{method}_{start.replace(':', '')}.json"
        if f.exists():
            r = json.loads(f.read_text(encoding="utf-8"))
        else:
            t0 = time.time()
            r = O.run(a.task_dir, method=method, start=start, workers=a.workers, log=lambda s: print(s, flush=True))
            if r["found"]:
                v = dual.verify(r["plan"])
                r.update(verified=v["status"] == "feasible", dual_status=v["status"], dual_max_diff=v["max_diff"])
            r["wall_seconds"] = round(time.time() - t0, 1)
            f.write_text(json.dumps(r, indent=1), encoding="utf-8")
        results.append(r)
        print(f"{method:4s} {start:9s} 找到 {r['found']}  收敛 {r['converged']}  容量 {r.get('dc_mw', float('nan')):.4f}  重启 {r['restarts']}  "
              f"两套校验 {r.get('dual_status')}  用时 {r.get('wall_seconds')} 秒", flush=True)
acc = O.acceptance(results)
print("\n验收：", "通过" if acc["passed"] else "未通过")
for k, v in acc["checks"].items():
    print(f"  {k}: {v}")
print(f"  最好值 {acc['best']}；各方法最好值 {acc['best_by_method']}；可用结果 {acc['n_good']}/{acc['n_planned']}；未达到停止条件 {acc['not_converged']}")
if a.min_dc is not None:
    flat = {r["method"]: r.get("dc_mw") for r in results if r["start"] == "flat" and r.get("found") and r.get("converged") and r.get("verified")}
    ok = bool(flat) and all(v >= a.min_dc for v in flat.values())
    print(f"  回归门槛 {a.min_dc} MW（平启动）：{flat} -> {'达到' if ok else '未达到'}")
gate = None
if a.min_dc is not None:
    gate = ok and set(flat) == set(a.methods)                # 每种方法的平启动都要有经确认的结果并达到门槛
(out / "acceptance.json").write_text(json.dumps(dict(acceptance=acc, regression_gate=gate, task_dir=str(a.task_dir)), indent=1), encoding="utf-8")
if not acc["passed"] or gate is False:
    raise SystemExit(1)                                      # 验收或回归门槛没过：以非零状态退出，后面的步骤不再进行
