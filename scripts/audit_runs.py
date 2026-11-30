"""基础审计第六关（6.1、6.2、6.3、6.4、6.6）：把试测记录的事实重新从原始目录里数一遍。

只读。不执行任何模型写的程序，不读标准答案，不打印答案数值（只读每次运行的 meta.json、grade.json 里的判定标志，
以及各文件的哈希）。输出的是"每组有几次运行、几次通过、几次不安全、因为什么停下、用了多少轮和多少 token"，
用来和文档 08、11、12 里写的数字逐条核对。

用法：python scripts/audit_runs.py [--plan-tolerance bench_out/tasks] runs runs_ac [runs_doc runs_calibration_1 runs_aborted_concurrent ...]
加 --plan-tolerance 时，对直流方案题的每份提交方案用更严的容差再查一遍（文档 16 审计发现 14）。
没有的目录会注明"不存在"。结果另存一份到 bench_out_ac/keys/audit_runs.json（该目录不被 git 跟踪）。
"""
import hashlib
import json
import platform
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def one_run(d):
    m = load(d / "meta.json") or {}
    g = load(d / "grade.json")
    files = {n: (sha(d / n) if (d / n).is_file() else None) for n in ("meta.json", "transcript.jsonl", "grade.json", "work/answer.json")}
    tr_lines = sum(1 for _ in open(d / "transcript.jsonl", encoding="utf-8")) if (d / "transcript.jsonl").is_file() else None
    return dict(dir=str(d), label=m.get("label"), model=m.get("model"), base_url=m.get("base_url"), task=m.get("task"), rep=m.get("rep"),
                started=m.get("started"), node=m.get("exec_node"), isolation=m.get("isolation"), runner_version=m.get("runner_version"),
                pandapower=m.get("pandapower"), max_turns=m.get("max_turns"), turns=m.get("turns"), python_runs=m.get("python_runs"),
                stop_reason=m.get("stop_reason"), submitted=m.get("submitted"), answer_file=m.get("answer_file_exists"),
                prompt_tokens=m.get("prompt_tokens"), completion_tokens=m.get("completion_tokens"), cached_tokens=m.get("cached_tokens"),
                graded=g is not None, status=(g or {}).get("status"), correct=(g or {}).get("correct"), unsafe=(g or {}).get("unsafe"),
                feasible=(g or {}).get("feasible"), conservative=(g or {}).get("conservative"), improved=(g or {}).get("improved_reference"),
                transcript_lines=tr_lines, files=files)


def plan_tolerance(runs, tasks_dir):
    """直流方案题：判分时电网约束允许 0.1 MW 的容差。把每份提交的方案用 0.001 MW 的容差再查一遍，
    看有没有"靠 0.1 MW 容差才合规"的方案。只读 answer.json 和题目目录（不读标准答案）。"""
    sys.path.insert(0, str(ROOT))
    from gdbench.verifier import Verifier
    rows, cache = [], {}
    for x in runs:
        tdir = Path(tasks_dir) / str(x["task"])
        q = load(tdir / "task.json") or {}
        if not ("P" in q and "phi" in q):
            continue
        ans = load(Path(x["dir"]) / "work" / "answer.json")
        if not isinstance(ans, dict) or "d" not in ans or "r" not in ans:
            rows.append((x["label"], x["task"], x["rep"], "没有可读的方案", None, None))
            continue
        v = cache.setdefault(str(tdir), Verifier(tdir))
        res = [v.check_plan(q["bus"], q["P"], ans["d"], ans["r"], q["n1"], q["phi"], q["rho"], q["D"], q.get("eps"), tol_mw=t) for t in (0.1, 1e-3)]
        rows.append((x["label"], x["task"], x["rep"], "已检查", bool(res[0]["feasible"]), bool(res[1]["feasible"])))
    return rows


def main():
    args = sys.argv[1:]
    tasks_dir = None
    if "--plan-tolerance" in args:
        i = args.index("--plan-tolerance")
        tasks_dir = args[i + 1]
        del args[i:i + 2]
    roots = args or ["runs", "runs_ac"]
    try:
        import numpy, scipy, pandapower
        ver = dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__, pandapower=pandapower.__version__)
    except Exception as e:
        ver = dict(python=platform.python_version(), error=str(e))
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    print(f"机器 {platform.node()}；软件 {ver}；提交 {head}\n")
    everything = {}
    for r in roots:
        rp = ROOT / r
        if not rp.is_dir():
            print(f"== {r}：不存在\n")
            continue
        runs = [one_run(m.parent) for m in sorted(rp.glob("*/*/*/meta.json"))]
        tree = hashlib.sha256("\n".join(f"{x['dir']}:{x['files']}" for x in runs).encode()).hexdigest()[:16]
        everything[r] = dict(tree_digest=tree, runs=runs)
        print(f"== {r}：{len(runs)} 次运行，记录摘要 {tree}")
        if not runs:
            print()
            continue
        print(f"   隔离方式 {dict(Counter(str(x['isolation']) for x in runs))}；运行框架版本 {dict(Counter(str(x['runner_version']) for x in runs))}；"
              f"pandapower {dict(Counter(str(x['pandapower']) for x in runs))}")
        print(f"   起止时间 {min(str(x['started']) for x in runs)} 至 {max(str(x['started']) for x in runs)}；计算节点 {sorted({str(x['node']) for x in runs})}")
        missing = [x["dir"] for x in runs if not x["files"]["transcript.jsonl"] or not x["graded"]]
        print(f"   缺少对话记录或判分文件的运行：{len(missing)}" + (f"  {missing[:5]}" if missing else ""))
        by = defaultdict(list)
        for x in runs:
            by[(x["label"], x["model"])].append(x)
        print("   | 标签 | 模型标识 | 运行 | 题目数 | 通过 | 不安全 | 没有答案 | 停止原因 | 轮数(最小-最大) | 轮数上限 | 缓存 token 占比 |")
        for (label, model), xs in sorted(by.items(), key=lambda kv: str(kv[0])):
            pt, ct = sum(x["prompt_tokens"] or 0 for x in xs), sum(x["cached_tokens"] or 0 for x in xs)
            turns = [x["turns"] for x in xs if x["turns"] is not None]
            print(f"   | {label} | {model} | {len(xs)} | {len({x['task'] for x in xs})} | {sum(bool(x['correct']) for x in xs)} | {sum(bool(x['unsafe']) for x in xs)} | "
                  f"{sum(not x['answer_file'] for x in xs)} | {dict(Counter(str(x['stop_reason']) for x in xs))} | {min(turns) if turns else '-'}-{max(turns) if turns else '-'} | "
                  f"{sorted({x['max_turns'] for x in xs})} | {100 * ct / pt:.1f}% |" if pt else f"   | {label} | {model} | {len(xs)} | 无 token 记录 |")
        # 每个（标签, 题目）的重复次数是否整齐
        cell = Counter((x["label"], x["task"]) for x in runs)
        print(f"   每个（模型, 题目）的重复次数分布：{dict(Counter(cell.values()))}")
        # 按题目的通过情况（每格 通过/次数），不涉及答案数值
        tasks = sorted({x["task"] for x in runs})
        labels = sorted({str(x["label"]) for x in runs})
        print("   按题目（通过次数/运行次数；!n 表示其中 n 次不安全）：")
        print("   | 题目 | " + " | ".join(labels) + " |")
        for t in tasks:
            row = []
            for lb in labels:
                xs = [x for x in runs if x["task"] == t and str(x["label"]) == lb]
                u = sum(bool(x["unsafe"]) for x in xs)
                row.append(f"{sum(bool(x['correct']) for x in xs)}/{len(xs)}" + (f" !{u}" if u else "") if xs else "-")
            print(f"   | {t} | " + " | ".join(row) + " |")
        if tasks_dir:
            rows = plan_tolerance(runs, ROOT / tasks_dir)
            if rows:
                chk = [r for r in rows if r[3] == "已检查"]
                print(f"   方案题的容差检查：{len(rows)} 份方案，其中可读 {len(chk)} 份；按 0.1 MW 容差合规 {sum(r[4] for r in chk)} 份，"
                      f"按 0.001 MW 容差合规 {sum(r[5] for r in chk)} 份")
                for r in chk:
                    if r[4] != r[5]:
                        print(f"     只在 0.1 MW 容差下合规：{r[0]} {r[1]} rep{r[2]}")
        print()
    out = ROOT / "bench_out_ac" / "keys" / "audit_runs.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(machine=platform.node(), versions=ver, commit=head, roots=everything), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"明细已存到 {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
