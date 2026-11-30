"""给新交流题组的运行判分（协议 2）。在被测环境之外运行。

对每次运行：
  1 用两套校验器的合并判定给最终答案归类（七类之一），写入该运行目录下的 grade2.json；
  2 逐个检查每轮的答案快照（内容相同的只查一次）：何时第一次出现合规方案、历史上最好的合规容量、
    第 15 轮结束时的状态。正式结果只看最终答案，快照只用于过程分析，不替代最终结果；
  3 对"声明没有找到合规方案"的运行，另记声明时用了多少轮和 token、快照里是否出现过合规方案。
接口或基础设施故障（stop_reason 为 error）的运行不计入，单独列出。

用法：python -m gdbench.score_runs_ac2 --runs runs_ac2 --keys bench_out_ac2/keys --tasks bench_out_ac2/tasks
输出：各运行目录的 grade2.json；<runs>/results_ac2.csv；屏幕上按模型的七类计数。CSV 里有参考容量之比，不要提交到仓库。
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from .ac_grade2 import CATEGORIES, LABEL, classify, read_answer

MID_TURN = 15
FIELDS = ["label", "model", "task", "rep", "protocol", "max_turns", "category", "correct", "unsafe", "value", "ratio", "ratio_best_known", "above_reference",
          "stop_reason", "submitted", "turns", "python_runs", "nonzero_returncodes", "python_timeouts", "bad_tool_calls",
          "prompt_tokens", "cached_tokens", "uncached_prompt_tokens", "completion_tokens", "wall_seconds",
          "first_feasible_turn", "best_snapshot_value", "best_snapshot_turn", "final_is_best_snapshot", "ever_feasible",
          f"turn{MID_TURN}_category", f"turn{MID_TURN}_value", f"turn{MID_TURN}_actual_turn", "violation_kinds"]


def snapshot_analysis(run_dir, meta, task_dir, key):
    """返回过程分析的各项。没有快照记录（协议 1 的运行）时返回空字典。"""
    snaps = meta.get("snapshots")
    if not snaps:
        return {}
    cache, series, last_data = {}, [], None
    for s in snaps:
        f = Path(run_dir) / "snapshots" / f"turn_{s['turn']:02d}.json"
        if f.is_file():
            last_data = f.read_bytes()
        if not s["exists"]:
            g = dict(category="no_answer")
        elif s["sha256"] is None:
            g = dict(category="bad_format")
        else:
            if s["sha256"] not in cache:
                cache[s["sha256"]] = classify(task_dir, key, last_data, check_files=False)
            g = cache[s["sha256"]]
        series.append(dict(turn=s["turn"], category=g["category"], value=g.get("value"), prompt_tokens=s["prompt_tokens"], completion_tokens=s["completion_tokens"]))
    ok = [x for x in series if x["category"] in ("pass", "conservative")]
    best = max(ok, key=lambda x: x["value"]) if ok else None
    mid = [x for x in series if x["turn"] <= MID_TURN]
    mid = mid[-1] if mid else None
    out = dict(first_feasible_turn=ok[0]["turn"] if ok else None, ever_feasible=bool(ok),
               best_snapshot_value=best["value"] if best else None, best_snapshot_turn=best["turn"] if best else None,
               series=series)
    if mid:
        out.update({f"turn{MID_TURN}_category": mid["category"], f"turn{MID_TURN}_value": mid["value"], f"turn{MID_TURN}_actual_turn": mid["turn"]})
    return out


def score_one(run_dir: Path, keys: Path, tasks: Path) -> dict:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    key = json.loads((keys / f"{meta['task']}.json").read_text(encoding="utf-8"))
    tdir = tasks / meta["task"]
    g = classify(tdir, key, read_answer(run_dir))
    proc = snapshot_analysis(run_dir, meta, tdir, key)
    if proc and g.get("value") is not None and proc.get("best_snapshot_value") is not None:
        proc["final_is_best_snapshot"] = g["value"] >= proc["best_snapshot_value"] - 1e-9
    if g["category"] == "declared_none":
        g["declared_after_turns"] = meta.get("turns")
        g["declared_after_tokens"] = (meta.get("prompt_tokens") or 0) + (meta.get("completion_tokens") or 0)
        g["feasible_snapshot_existed"] = proc.get("ever_feasible")
    g["process"] = proc
    (run_dir / "grade2.json").write_text(json.dumps(g, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    row = {k: meta.get(k) for k in FIELDS if k in meta}
    row.update({k: g.get(k) for k in ("category", "correct", "unsafe", "value", "ratio", "ratio_best_known", "above_reference")})
    row.update({k: v for k, v in proc.items() if k in FIELDS})
    row["violation_kinds"] = "|".join(g.get("violation_kinds") or [])
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--keys", required=True)
    ap.add_argument("--tasks", required=True)
    a = ap.parse_args()
    metas = sorted(Path(a.runs).glob("*/*/*/meta.json"))
    infra, rows = [], []
    for mf in metas:
        meta = json.loads(mf.read_text(encoding="utf-8"))
        if meta.get("stop_reason") == "error":
            infra.append((meta.get("label"), meta.get("task"), meta.get("rep"), str(meta.get("error"))[:120]))
            continue
        rows.append(score_one(mf.parent, Path(a.keys), Path(a.tasks)))
    with open(Path(a.runs) / "results_ac2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(Counter)
    for r in rows:
        by[(r["label"], r.get("max_turns"))][r["category"]] += 1
    print("按模型和轮数上限的七类计数（分母是全部有效运行；无法确认的单独列出，不删除）：")
    print("| 模型 | 轮数上限 | 有效运行 | " + " | ".join(LABEL[c] for c in CATEGORIES) + " |")
    for (label, mt), c in sorted(by.items(), key=lambda kv: (str(kv[0][0]), kv[0][1] or 0)):
        print(f"| {label} | {mt} | {sum(c.values())} | " + " | ".join(str(c.get(k, 0)) for k in CATEGORIES) + " |")
    if infra:
        print(f"\n接口或基础设施故障，不计入、原样保留、需重跑：{len(infra)} 次")
        for x in infra:
            print("  ", x)
    print(f"\n明细见 {Path(a.runs) / 'results_ac2.csv'}")


if __name__ == "__main__":
    main()
