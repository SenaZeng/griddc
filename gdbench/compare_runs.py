"""同题配对比较两批运行的资源消耗（例如规则清单题面对工程文件题面）。

用法：python -m gdbench.compare_runs --a runs --b runs_doc --label qwen-max --tasks T04 T08 T12
只读 meta.json，不读标准答案。两批都要有同一模型、同一批题目的记录。
"""
import argparse
import json
import statistics
from pathlib import Path

METRICS = [("turns", "轮数"), ("prompt_tokens", "输入 token"), ("completion_tokens", "输出 token"),
           ("python_runs", "运行代码次数"), ("python_errors", "代码报错次数"), ("wall_seconds", "用时（秒）")]


def load(root, label, task):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(root).glob(f"{label}/{task}/rep*/meta.json"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--tasks", nargs="+", required=True)
    a = ap.parse_args()
    A = {t: load(a.a, a.label, t) for t in a.tasks}
    B = {t: load(a.b, a.label, t) for t in a.tasks}
    print(f"{a.label}：{a.a}（{sum(map(len, A.values()))} 次） 对 {a.b}（{sum(map(len, B.values()))} 次），题目 {' '.join(a.tasks)}")
    print(f"{'指标':<14}{'A 均值':>12}{'B 均值':>12}{'B/A':>8}   各题 B/A")
    for key, name in METRICS:
        ma = statistics.mean(m[key] for ms in A.values() for m in ms)
        mb = statistics.mean(m[key] for ms in B.values() for m in ms)
        per = []
        for t in a.tasks:
            x, y = statistics.mean(m[key] for m in A[t]), statistics.mean(m[key] for m in B[t])
            per.append(f"{t} {y / x:.2f}" if x else f"{t} -")
        print(f"{name:<14}{ma:>12.1f}{mb:>12.1f}{(mb / ma if ma else float('nan')):>8.2f}   {'  '.join(per)}")
    print("每组只有 3 次运行，比值只能看方向，不能当作精确的倍数。")


if __name__ == "__main__":
    main()
