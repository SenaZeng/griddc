"""主档判分之后，按题统计"全部未通过"的复查是否触发（文档 25 第 11、12 节）。只读，不改任何文件，不调用模型。

  python scripts/ac_review_trigger.py --group public      # 公开题主档，读 runs_ac2/main/results_ac2.csv
  python scripts/ac_review_trigger.py --group holdout     # 保留题主档，读不公开目录里的同名文件；这一组的输出不要粘贴

先运行判分（score_runs_ac2）。规则：
  - 有效运行：进了判分明细的运行。接口或基础设施故障（含改名留存的 __infra1）、人工登记为故障的、不是完整结束记录的都不算有效，也不算未通过。
  - 某题的有效运行里通过次数为 0：触发复查。
  - 某题一次有效运行都没有：不触发，报告为"没有有效结果"，不写成通过率 0%。
  - 某个模型在某题上没有有效运行：列出来，这道题不能表述为"三个模型全部未通过"。
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
INFRA = ("api", "api_response", "exec_infra")


def private_dir() -> Path:
    return Path(os.environ.get("GRIDDC_PRIVATE", str(Path.home() / "griddc_private"))).resolve()


def not_valid(runs: Path) -> dict:
    """没有进入判分的记录目录，按题和模型归类。判据与判分程序相同。"""
    from gdbench.score_runs_ac2 import record_problem
    out = defaultdict(lambda: defaultdict(list))
    for d in sorted(runs.glob("*/*/rep*")):
        if not d.is_dir():
            continue
        label, task = d.parent.parent.name, d.parent.name
        if (d / "resolution.json").is_file():
            kind = "人工登记为基础设施故障"
        elif not (d / "meta.json").is_file():
            kind = "不完整：没有 meta.json"
        else:
            why, m = record_problem(d)
            if why:
                kind = f"不完整：{why}"
            elif m.get("stop_reason") == "error" and m.get("error_kind") in INFRA:
                kind = "接口或基础设施故障"
            else:
                continue
        out[task][label].append(f"{d.name}（{kind}）")
    return out


def tally(runs: Path, plan: dict, tier: str, public: bool) -> list:
    f = runs / "results_ac2.csv"
    if not f.is_file():
        raise SystemExit(f"找不到 {f}：请先运行判分")
    with open(f, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    expected = defaultdict(int)
    for it in plan["per_model"]:
        if it["tier"] == tier and it["public"] is public:
            expected[it["task"]] += 1
    aside, models, out = not_valid(runs), plan["models"], []
    for task in sorted(expected):
        mine = [r for r in rows if r["task"] == task]
        valid_by = {m: sum(1 for r in mine if r["label"] == m) for m in models}
        n_pass = sum(1 for r in mine if str(r.get("correct")).lower() == "true")
        state = "没有有效结果" if not mine else "触发复查" if n_pass == 0 else "不触发"
        out.append(dict(task=task, planned=expected[task] * len(models), valid=len(mine), passed=n_pass, state=state,
                        models_without_valid=[m for m in models if valid_by[m] == 0], valid_by_model=valid_by,
                        not_valid={m: v for m, v in aside.get(task, {}).items()}))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", choices=["public", "holdout"], required=True)
    ap.add_argument("--tier", default="main", help="复查只由主档触发；补充档只供查看")
    a = ap.parse_args()
    public = a.group == "public"
    runs = (ROOT if public else private_dir()) / "runs_ac2" / a.tier
    plan = json.loads((ROOT / "bench_out_ac" / "run_plan.json").read_text(encoding="utf-8"))
    res = tally(runs, plan, a.tier, public)
    if not public:
        print("（保留题：以下输出只留在本机，不要粘贴）")
    print("| 题号 | 应有次数 | 有效运行 | 通过 | 结论 | 没有有效运行的模型 |")
    print("|---|---|---|---|---|---|")
    for r in res:
        print(f"| {r['task']} | {r['planned']} | {r['valid']} | {r['passed']} | {r['state']} | {'、'.join(r['models_without_valid']) or '无'} |")
    for r in res:
        for m, v in sorted(r["not_valid"].items()):
            print(f"   {r['task']} {m} 不计入的记录：{'；'.join(v)}")
    hit = [r["task"] for r in res if r["state"] == "触发复查"]
    none = [r["task"] for r in res if r["state"] == "没有有效结果"]
    print("\n触发复查的题：" + ("、".join(hit) if hit else "无") + "。" + (f"没有有效结果的题：{'、'.join(none)}。" if none else ""))
    if a.tier != "main":
        print("注意：这是补充档，按文档 25 第 11 节不单独触发复查。")
    out = runs / "review_trigger.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"明细存在 {out}（与判分明细放在一起，不提交到仓库）")


if __name__ == "__main__":
    main()
