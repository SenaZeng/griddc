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
        if "rows" not in r:
            print(f"跳过旧格式的结果文件 {p.name}（建议删除 {d / 'tasks'} 后重新运行）")
            continue
        for row in r["rows"]:
            row = {k: v for k, v in row.items() if not isinstance(v, list)}  # 列表型的明细留在 json 里
            row["runtime_s"] = r["runtime_s"]
            rows.append(row)
    n_expected = len(tasks.expand_tasks(cfg))
    if not rows:
        raise SystemExit(f"{d / 'tasks'} 下没有任何结果文件，请先运行任务")
    df = pd.DataFrame(rows).sort_values(["task_id", "eps", "phi", "rho", "deadline_h"])
    out = d / "summary.csv"
    df.to_csv(out, index=False)
    n_done = df.task_id.nunique()
    print(f"已汇总 {n_done}/{n_expected} 个任务，共 {len(df)} 行 -> {out}")
    if n_done < n_expected:
        missing = sorted(set(range(n_expected)) - set(df.task_id))
        print(f"缺失的任务编号（可重新提交）：{missing[:20]}{' ...' if len(missing) > 20 else ''}")
