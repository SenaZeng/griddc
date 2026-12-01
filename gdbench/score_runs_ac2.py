"""给新交流题组的运行判分（协议 2）。在被测环境之外运行。

对每次运行：
  1 用两套校验器的合并判定给最终答案归类（七类之一），写入该运行目录下的 grade2.json；
  2 逐个检查每轮的答案快照（内容相同的只查一次）：何时第一次出现合规方案、历史上最好的合规容量、
    第 15 轮结束时的状态。正式结果只看最终答案，快照只用于过程分析，不替代最终结果；
  3 对"声明没有找到合规方案"的运行，另记声明时用了多少轮和 token、快照里是否出现过合规方案。
确认属于接口或基础设施故障的运行（模型接口调用失败、接口返回不成形、代码执行环境失败）不计入，单独列出。
运行框架自身出错而结束的运行不属于这一类：照常判分、计入分母，另外标出供人工查看。
快照或最终答案与运行时记下的哈希对不上的运行不判分，列出后以非零状态退出。
不是一份完整结束记录的（meta.json 不完整，或运行驱动记下的返回码不是 0），以及人工登记为基础设施故障而留存的，都不判分、不计入有效运行，单独列出
（文档 25 第 12、14 节；完整性的判据与运行驱动 scripts/ac_run_suite.py 相同）。

用法：python -m gdbench.score_runs_ac2 --runs runs_ac2 --keys bench_out_ac2/keys --tasks bench_out_ac2/tasks
输出：各运行目录的 grade2.json；<runs>/results_ac2.csv；屏幕上按模型的七类计数。CSV 里有参考容量之比，不要提交到仓库。
"""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from .ac_grade2 import CATEGORIES, FEASIBLE, LABEL, classify, read_answer

MID_TURN = 15
FIELDS = ["label", "model", "task", "rep", "protocol", "max_turns", "category", "correct", "unsafe", "value", "ratio", "ratio_best_known", "above_reference",
          "stop_reason", "submitted", "turns", "python_runs", "nonzero_returncodes", "python_timeouts", "bad_tool_calls",
          "prompt_tokens", "cached_tokens", "uncached_prompt_tokens", "completion_tokens", "wall_seconds",
          "stage", "subkind", "ended_with_harness_error", "cause_review", "error_kind",
          "first_feasible_turn", "best_snapshot_value", "best_snapshot_turn", "final_keeps_best_feasible_value", "final_same_file_as_best_snapshot", "ever_feasible",
          f"turn{MID_TURN}_category", f"turn{MID_TURN}_value", f"turn{MID_TURN}_actual_turn", "violation_kinds"]


class RecordError(Exception):
    """运行记录不完整或被改动：快照缺失、哈希对不上、最终答案与记录不符。这样的运行不判分，列出来人工处理。"""


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def check_records(run_dir, meta, final_raw):
    """核对快照记录、快照文件和最终答案。返回 {哈希: 内容}。

    运行框架的规则：每一轮结束后记一条；答案文件的内容与上一次存下的副本不同时才另存一份
    （中间被删除过、后来又恢复成原内容的，不重复存）。这里按同一规则推出应有的文件集合，与实际逐一对照。"""
    snaps = meta.get("snapshots")
    sdir = Path(run_dir) / "snapshots"
    if int(meta.get("protocol") or 1) != 2:
        if snaps or sdir.exists():
            raise RecordError("协议 1 的运行不应有快照记录")
        return {}
    if snaps is None:
        raise RecordError("协议 2 的运行缺少快照记录")
    turns = [s["turn"] for s in snaps]
    if turns != list(range(1, int(meta.get("turns") or 0) + 1)):
        raise RecordError(f"快照记录的轮次不完整或不连续：共 {meta.get('turns')} 轮，记录的轮次为 {turns}")
    data, stored, expect = {}, None, set()
    for s in snaps:
        if s["sha256"] is not None and not s["exists"]:
            raise RecordError(f"第 {s['turn']} 轮的记录自相矛盾")
        if s["sha256"] is not None and s["sha256"] != stored:
            name = f"turn_{s['turn']:02d}.json"
            f = sdir / name
            if not f.is_file() or f.is_symlink():
                raise RecordError(f"第 {s['turn']} 轮的快照文件缺失")
            b = f.read_bytes()
            if _sha(b) != s["sha256"]:
                raise RecordError(f"第 {s['turn']} 轮的快照文件与记录的哈希不符")
            data[s["sha256"]] = b
            expect.add(name)
            stored = s["sha256"]
        elif s["sha256"] is not None and s["sha256"] not in data:
            raise RecordError(f"第 {s['turn']} 轮记录的内容没有对应的副本")
    actual = {f.name for f in sdir.iterdir()} if sdir.is_dir() else set()
    if actual != expect:
        raise RecordError(f"快照目录里的文件与记录不符：多出 {sorted(actual - expect)}，缺少 {sorted(expect - actual)}")
    now = None if final_raw is None else _sha(final_raw)
    if snaps:
        last = snaps[-1]
        if last["exists"] != (final_raw is not None) or (last["sha256"] is not None and last["sha256"] != now):
            raise RecordError("最终答案与最后一轮的快照记录不符（运行结束后答案文件被改动过，或记录不完整）")
    elif final_raw is not None:
        raise RecordError("一轮都没有完成，却有答案文件")
    if meta.get("submitted") and meta.get("answer_sha256_at_submit") != now:
        raise RecordError("最终答案与提交时记下的哈希不符")
    return data


def snapshot_analysis(meta, data, task_dir, key, final):
    """过程分析。没有快照记录（协议 1 的运行）时返回空字典。"""
    snaps = meta.get("snapshots")
    if not snaps:
        return {}
    cache, series = {}, []
    for s in snaps:
        if not s["exists"]:
            g = dict(category="no_answer")
        elif s["sha256"] is None:
            g = dict(category="bad_format")
        else:
            if s["sha256"] not in cache:
                cache[s["sha256"]] = classify(task_dir, key, data[s["sha256"]], check_files=False)
            g = cache[s["sha256"]]
        series.append(dict(turn=s["turn"], category=g["category"], value=g.get("value"), sha256=s["sha256"],
                           prompt_tokens=s["prompt_tokens"], completion_tokens=s["completion_tokens"]))
    ok = [x for x in series if x["category"] in FEASIBLE]
    best = max(ok, key=lambda x: x["value"]) if ok else None
    mid = [x for x in series if x["turn"] <= MID_TURN]
    mid = mid[-1] if mid else None
    out = dict(first_feasible_turn=ok[0]["turn"] if ok else None, ever_feasible=bool(ok),
               best_snapshot_value=best["value"] if best else None, best_snapshot_turn=best["turn"] if best else None, series=series)
    if best:
        # 两个不同的指标：最终方案是否合规且容量不低于历史上最好的合规容量；最终方案是否就是那一份（内容相同）。
        out["final_keeps_best_feasible_value"] = final["category"] in FEASIBLE and final["value"] >= best["value"] - 1e-9
        out["final_same_file_as_best_snapshot"] = series[-1]["sha256"] == best["sha256"]
    if mid:
        out.update({f"turn{MID_TURN}_category": mid["category"], f"turn{MID_TURN}_value": mid["value"], f"turn{MID_TURN}_actual_turn": mid["turn"]})
    return out


INFRA = ("api", "api_response", "exec_infra")       # 这几种出错来源属于接口或基础设施故障，按文档 13 不计入、原样保留、重跑一次
STOP_REASONS = ("submitted", "max_turns", "token_budget", "error")
META_KEYS = ("task", "label", "rep", "model", "protocol", "max_turns", "max_tokens", "turns", "started", "wall_seconds", "stop_reason")


def record_problem(run_dir: Path):
    """是不是一份完整的结束记录。完整返回 (None, meta)，否则返回 (原因, None)。判据与运行驱动相同。"""
    try:
        m = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    except Exception:
        return "meta.json 读不出来", None
    if not isinstance(m, dict):
        return "meta.json 不是一份记录", None
    missing = [k for k in META_KEYS if m.get(k) is None]
    if missing:
        return f"meta.json 缺少 {missing}", None
    if m["stop_reason"] not in STOP_REASONS or (m["stop_reason"] == "error" and not m.get("error_kind")):
        return "结束方式不是运行框架会写下的", None
    for ef in (run_dir.with_name(f".exit_{run_dir.name}.json"), run_dir / "driver_exit.json"):
        if ef.is_file():
            try:
                rc = json.loads(ef.read_text(encoding="utf-8")).get("returncode")
            except Exception:
                return "返回码记录读不出来", None
            if rc != 0:
                return f"运行框架的返回码是 {rc}", None
    return None, m


def score_one(run_dir: Path, keys: Path, tasks: Path) -> dict:
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    key = json.loads((keys / f"{meta['task']}.json").read_text(encoding="utf-8"))
    tdir = tasks / meta["task"]
    raw = read_answer(run_dir)
    data = check_records(run_dir, meta, raw)
    g = classify(tdir, key, raw)
    proc = snapshot_analysis(meta, data, tdir, key, g)
    if g["category"] == "declared_none":
        g["declared_after_turns"] = meta.get("turns")
        g["declared_after_tokens"] = (meta.get("prompt_tokens") or 0) + (meta.get("completion_tokens") or 0)
        g["feasible_snapshot_existed"] = proc.get("ever_feasible")
    g["process"] = proc
    # 不是接口或执行环境故障、却以出错结束：原因待核实。可能是模型给出了运行框架处理不了的输出（算模型的），
    # 也可能是运行框架自己的缺陷（不算模型的）。这里只标出，不自动归因；处理原则见文档 20 第 8 节。
    g["ended_with_harness_error"] = meta.get("stop_reason") == "error"
    g["cause_review"] = "pending" if g["ended_with_harness_error"] else None
    (run_dir / "grade2.json").write_text(json.dumps(g, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    row = {k: meta.get(k) for k in FIELDS if k in meta}
    row.update({k: g.get(k) for k in ("category", "correct", "unsafe", "value", "ratio", "ratio_best_known", "above_reference", "stage", "subkind", "ended_with_harness_error", "cause_review")})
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
    infra, rows, broken, harness, incomplete = [], [], [], [], []
    for mf in metas:
        d = mf.parent
        where = (d.parent.parent.name, d.parent.name, d.name)          # 模型、题号、记录目录名（取自路径，记录本身可能不完整）
        if (d / "resolution.json").is_file():                           # 人工登记为基础设施故障而留存的记录
            infra.append(where + ("人工登记", "见该目录下的 resolution.json"))
            continue
        why, meta = record_problem(d)
        if why:
            incomplete.append(where + (why,))
            continue
        who = (meta.get("label"), meta.get("task"), meta.get("rep"))
        if meta.get("stop_reason") == "error" and meta.get("error_kind") in INFRA:
            infra.append(who + (meta.get("error_kind"), str(meta.get("error"))[:120]))
            continue
        try:
            rows.append(score_one(mf.parent, Path(a.keys), Path(a.tasks)))
        except RecordError as e:
            broken.append(who + (str(e),))
            continue
        if meta.get("stop_reason") == "error":
            harness.append(who + (meta.get("error_kind"), str(meta.get("error"))[:120]))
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
    if harness:
        print(f"\n以出错结束、原因待核实的运行：{len(harness)} 次。暂按最终答案判分并计入上表；逐个查明原因之前，上表不是正式结果（处理原则见文档 20 第 8 节）：")
        for x in harness:
            print("  ", x)
    if incomplete:
        print(f"\n不是完整的结束记录，没有判分，不计入有效运行：{len(incomplete)} 次（原样保留；处理办法见文档 25 第 12、14 节）：")
        for x in incomplete:
            print("  ", x)
    if broken:
        print(f"\n记录不完整或被改动，没有判分：{len(broken)} 次。须先查清：")
        for x in broken:
            print("  ", x)
    print(f"\n明细见 {Path(a.runs) / 'results_ac2.csv'}")
    if broken:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
