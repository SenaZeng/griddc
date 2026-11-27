"""第 3 步：汇总所有任务结果为一张表。
用法：python scripts/collect.py --config configs/rts24_base.yaml
"""
import argparse
import json

import pandas as pd

from griddc import tasks

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = tasks.load_config(a.config)
    d = tasks.results_dir(cfg)
    rows = []
    for p in sorted((d / "tasks").glob("task_*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        r.pop("config", None)
        rows.append(r)
    n_expected = len(tasks.expand_tasks(cfg))
    if not rows:
        raise SystemExit(f"{d / 'tasks'} 下没有任何结果文件，请先运行任务")
    df = pd.DataFrame(rows).sort_values("task_id")
    out = d / "summary.csv"
    df.to_csv(out, index=False)
    print(f"已汇总 {len(df)}/{n_expected} 个任务 -> {out}")
    if len(df) < n_expected:
        missing = sorted(set(range(n_expected)) - set(df.task_id))
        print(f"缺失的任务编号（可重新提交）：{missing[:20]}{' ...' if len(missing) > 20 else ''}")
