"""对试测记录判分并汇总。在容器之外运行，只有这里读取标准答案。

用法：python -m gdbench.score_runs --runs runs --keys bench_out/keys --tasks bench_out/tasks
输出：每次运行目录下的 grade.json，以及 runs/results.csv 和按模型、按题目的汇总。
"""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from . import ac_grade, grade

FIELDS = ["label", "task", "rep", "status", "correct", "unsafe", "conservative", "fingerprint_match", "error_level1",
          "error_level2", "value", "truth", "rel_error_pct", "stop_reason", "submitted", "turns", "python_runs",
          "python_errors", "python_timeouts", "bad_tool_calls", "prompt_tokens", "completion_tokens", "cached_tokens", "wall_seconds"]


def score_one(run_dir: Path, keys: Path, tasks: Path) -> dict:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    key = json.loads((keys / f"{meta['task']}.json").read_text(encoding="utf-8"))
    ans_file = run_dir / "work" / "answer.json"
    if ans_file.is_symlink() or (ans_file.exists() and (not ans_file.is_file() or ans_file.stat().st_size > 1_000_000)):
        g = dict(correct=False, status="bad_input", detail="answer.json 不是工作目录里的普通文件，或者过大")   # 不跟随模型建的链接
    elif not ans_file.exists():
        g = dict(correct=False, status="no_answer")
    else:
        try:
            ans = json.loads(ans_file.read_text(encoding="utf-8"))
        except Exception:
            g = dict(correct=False, status="bad_input", detail="answer.json 不是合法的 JSON")
        else:
            # 用题库里的原始数据判分，不用模型工作目录里可能被改动过的文件
            if key.get("kind") == "ac_plan":
                g = ac_grade.grade_ac(tasks / meta["task"], key, ans)
            else:
                g = grade.grade_file(tasks / meta["task"], key, ans)
    (run_dir / "grade.json").write_text(json.dumps(g, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    row = {k: meta.get(k) for k in FIELDS + ["model_reported"] if k in meta}
    row.update({k: g.get(k) for k in ("status", "correct", "unsafe", "conservative", "fingerprint_match", "value")})
    row["error_level1"] = "|".join(g.get("error_level1", []))
    row["error_level2"] = "|".join(g.get("error_level2", []))
    truth = key["reference_frozen"]["dc_mw"] if key.get("kind") == "ac_plan" else key["truth"]
    if isinstance(truth, (int, float)):
        row["truth"] = truth
        if isinstance(g.get("value"), (int, float)) and truth:
            row["rel_error_pct"] = round(100 * (g["value"] / truth - 1), 3)
    if key.get("kind") == "ac_plan":
        row["error_level2"] = "|".join(g.get("violation_kinds", []))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="runs")
    ap.add_argument("--keys", default="bench_out/keys")
    ap.add_argument("--tasks", default="bench_out/tasks")
    a = ap.parse_args()
    rows = [score_one(m.parent, Path(a.keys), Path(a.tasks)) for m in sorted(Path(a.runs).glob("*/*/*/meta.json"))]
    infra = [r for r in rows if r.get("stop_reason") == "error"]
    if infra:   # 接口或环境故障不是模型的作答，不计入正确率；应删除这些目录后重跑
        print("以下运行因接口或环境故障中断，不计入统计，请删除对应目录后重跑：")
        for r in infra:
            print(f"   {a.runs}/{r['label']}/{r['task']}/rep{r['rep']}")
        rows = [r for r in rows if r.get("stop_reason") != "error"]
    if not rows:
        raise SystemExit("没有找到运行记录")
    with open(Path(a.runs) / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS + ["model_reported"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    by = defaultdict(list)
    for r in rows:
        by[r["label"]].append(r)
    for label, rs in by.items():
        n = len(rs)
        ok = sum(bool(r["correct"]) for r in rs)
        print(f"\n== {label}：{n} 次运行，正确 {ok}（{100 * ok / n:.0f}%），不安全 {sum(bool(r.get('unsafe')) for r in rs)}，"
              f"未交或格式错 {sum(r['status'] != 'answered' for r in rs)}")
        per_rep = defaultdict(list)
        for r in rs:
            per_rep[r["rep"]].append(bool(r["correct"]))
        rates = [100 * sum(v) / len(v) for v in per_rep.values()]
        if len(rates) > 1:
            print(f"   各轮正确率：{', '.join(f'{x:.0f}%' for x in rates)}；均值 {statistics.mean(rates):.1f}%，标准差 {statistics.stdev(rates):.1f}")
        print(f"   平均每次：{statistics.mean(r['turns'] for r in rs):.1f} 轮，输入 {statistics.mean(r['prompt_tokens'] for r in rs) / 1000:.0f}k、"
              f"输出 {statistics.mean(r['completion_tokens'] for r in rs) / 1000:.0f}k token，{statistics.mean(r['wall_seconds'] for r in rs):.0f} 秒")
        wrong = [r for r in rs if not r["correct"]]
        if wrong:
            answered = [r for r in wrong if r["status"] == "answered"]
            fm = defaultdict(int)
            for r in answered:
                fm[r.get("fingerprint_match") or "不适用"] += 1
            print(f"   错误 {len(wrong)} 次：算出了数但不对 {len(answered)}（其中不安全 {sum(bool(r.get('unsafe')) for r in answered)}，"
                  f"保守 {sum(bool(r.get('conservative')) for r in answered)}）；没交答案 {sum(r['status'] == 'no_answer' for r in wrong)}；"
                  f"格式不合法 {sum(r['status'] == 'bad_input' for r in wrong)}")
            if answered:
                print("   错误指纹命中：" + "，".join(f"{k} {v}" for k, v in sorted(fm.items())))
        ids = sorted({str(r.get("model_reported")) for r in rs if r.get("model_reported")})
        if ids:
            print("   接口返回的模型标识：" + "，".join(ids))
        per_task = defaultdict(list)
        for r in rs:
            per_task[r["task"]].append(r)
        for t in sorted(per_task):
            marks = "".join("✓" if r["correct"] else ("!" if r.get("unsafe") else "×") for r in sorted(per_task[t], key=lambda r: r["rep"]))
            notes = {r["error_level2"] for r in per_task[t] if r.get("error_level2")}
            print(f"   {t} {marks}" + (f"  线索：{', '.join(sorted(notes))}" if notes else ""))
    print(f"\n（✓ 正确，! 错且在不安全一侧，× 其他错误）明细见 {Path(a.runs) / 'results.csv'}")


if __name__ == "__main__":
    main()
