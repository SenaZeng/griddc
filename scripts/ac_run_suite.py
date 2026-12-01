"""新题组的正式运行（文档 13 第 6、9 节）：生成运行清单，并按清单逐个调用运行框架。只有 run 子命令会调用模型。

  models             从 AC01 的运行记录里取出三个模型当时的调用参数，写成 bench_out_ac/models_ac2.json（密钥所在的环境变量名由你补上，只写名字）
  plan               按文档 13 生成运行清单 bench_out_ac/run_plan.json：每个模型主档（公开题每题 3 次、保留题每题 2 次），补充档（至多 4 道公开题、每题 2 次）
  run --label L      执行某一个模型的清单：先主档后补充档，一次一个，已有记录的跳过；同一个模型不允许两个进程同时跑
                     加 --dry-run 只显示会做什么，不调用模型

预算（文档 13 第 6 节）：主档 30 轮、150 万 token；补充档 60 轮、300 万 token；单段代码都是 600 秒、4 核。
接口或基础设施故障造成的运行：不计入、原样保留（目录改名留存）、重跑一次；重跑仍是这类故障的，留着不再重跑，报告出来。
公开题的运行记录在 runs_ac2/；保留题的隔离副本和运行记录都在仓库之外的不公开目录里。
开始之前先通过 scripts/ac_prerun_check.py。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIERS = dict(main=dict(max_turns=30, max_tokens=1_500_000), supp=dict(max_turns=60, max_tokens=3_000_000))
EXEC_TIMEOUT = 600
REPS = dict(public=3, holdout=2, supp=2)
SUPP_FIRST, SUPP_SUBSTITUTE, SUPP_MAX = (1, 3, 4, 6), (2, 7, 5), 4       # 补充档的选题顺序和替补顺序（题目表的行号），文档 13 第 6 节
INFRA = ("api", "api_response", "exec_infra")


def private_dir() -> Path:
    return Path(os.environ.get("GRIDDC_PRIVATE", str(Path.home() / "griddc_private"))).resolve()


def supp_numbers(available) -> list:
    chosen = [n for n in SUPP_FIRST if n in available]
    for n in SUPP_SUBSTITUTE:
        if len(chosen) < SUPP_MAX and n in available:
            chosen.append(n)
    return chosen[:SUPP_MAX]


def build_plan(public_numbers, holdout_numbers) -> list:
    """一个模型的运行清单，顺序固定：主档按重复编号一轮一轮来（每轮先公开题后保留题），然后是补充档。"""
    items = []
    for rep in range(1, max(REPS["public"], REPS["holdout"]) + 1):
        if rep <= REPS["public"]:
            items += [dict(tier="main", task=f"AC1{n}", public=True, rep=rep) for n in sorted(public_numbers)]
        if rep <= REPS["holdout"]:
            items += [dict(tier="main", task=f"AC5{n}", public=False, rep=rep) for n in sorted(holdout_numbers)]
    for rep in range(1, REPS["supp"] + 1):
        items += [dict(tier="supp", task=f"AC1{n}", public=True, rep=rep) for n in supp_numbers(set(public_numbers))]
    return items


def cmd_models(a):
    found = {}
    for mf in sorted((ROOT / a.runs).glob("*/AC01/rep*/meta.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        cfg = dict(label=m["label"], model=m["model"], base_url=m["base_url"], extra=m.get("extra"), key_env="")
        if m["label"] in found and found[m["label"]] != cfg:
            raise SystemExit(f"{m['label']} 的几次运行调用参数不一致，请人工确认")
        found[m["label"]] = cfg
    out = ROOT / "bench_out_ac" / "models_ac2.json"
    out.write_text(json.dumps(sorted(found.values(), key=lambda c: c["label"]), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"从 {a.runs} 取出 {len(found)} 个模型的调用参数，写到 {out.relative_to(ROOT)}。")
    for c in found.values():
        print(f"   {c['label']}：模型名 {c['model']}，接口 {c['base_url']}，附加参数 {c['extra']}")
    print("请在这个文件里给每个模型填上 key_env（存放密钥的环境变量的名字，只写名字，不写密钥），核对无误后提交。")


def cmd_plan(a):
    pub = sorted(x["number"] for x in json.loads((ROOT / "bench_out_ac" / "suite_public.json").read_text(encoding="utf-8")))
    hold = sorted(int(p.stem[-1]) for p in (private_dir() / "keys").glob("AC5*.json"))
    models = json.loads((ROOT / "bench_out_ac" / "models_ac2.json").read_text(encoding="utf-8"))
    items = build_plan(pub, hold)
    plan = dict(tiers=TIERS, exec_timeout=EXEC_TIMEOUT, public=[f"AC1{n}" for n in pub], holdout=[f"AC5{n}" for n in hold],
                supplementary=[f"AC1{n}" for n in supp_numbers(set(pub))], per_model=items, models=[m["label"] for m in models])
    (ROOT / "bench_out_ac" / "run_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    n_main, n_supp = sum(1 for x in items if x["tier"] == "main"), sum(1 for x in items if x["tier"] == "supp")
    print(f"公开题 {len(pub)} 道，保留题 {len(hold)} 道；补充档用 {plan['supplementary']}。")
    print(f"每个模型 {len(items)} 次（主档 {n_main}，补充档 {n_supp}）；{len(models)} 个模型共 {len(items) * len(models)} 次。清单：bench_out_ac/run_plan.json")


def paths(item, label):
    base = ROOT if item["public"] else private_dir()
    sandbox = (ROOT / "sandbox_ac" if item["public"] else private_dir() / "sandbox") / item["task"]
    return sandbox, base / "runs_ac2" / item["tier"] / label / item["task"] / f"rep{item['rep']}"


def state(out: Path) -> str:
    """done：有正常的记录；infra：记录是接口或基础设施故障；none：没有记录。"""
    mf = out / "meta.json"
    if not mf.is_file():
        return "none"
    m = json.loads(mf.read_text(encoding="utf-8"))
    return "infra" if m.get("stop_reason") == "error" and m.get("error_kind") in INFRA else "done"


def launch(cfg, item, sandbox, out, a):
    t = TIERS[item["tier"]]
    cmd = [sys.executable, "-m", "gdbench.runner", "--task", str(sandbox), "--model", cfg["model"], "--label", cfg["label"], "--base-url", cfg["base_url"],
           "--key-env", cfg["key_env"], "--rep", str(item["rep"]), "--out", str(out), "--isolation", "slurm", "--protocol", "2",
           "--max-turns", str(t["max_turns"]), "--max-tokens", str(t["max_tokens"]), "--exec-timeout", str(EXEC_TIMEOUT)]
    if cfg.get("extra"):
        cmd += ["--extra", cfg["extra"]]
    if a.srun_args:
        cmd += ["--srun-args", a.srun_args]
    quiet = None if item["public"] else subprocess.DEVNULL          # 保留题的运行不在屏幕上显示内容
    return subprocess.run(cmd, cwd=ROOT, stdout=quiet, stderr=quiet).returncode


def cmd_run(a):
    plan = json.loads((ROOT / "bench_out_ac" / "run_plan.json").read_text(encoding="utf-8"))
    cfg = {m["label"]: m for m in json.loads((ROOT / "bench_out_ac" / "models_ac2.json").read_text(encoding="utf-8"))}.get(a.label)
    if cfg is None or a.label not in plan["models"]:
        raise SystemExit(f"运行清单里没有模型 {a.label}")
    if not cfg.get("key_env"):
        raise SystemExit("models_ac2.json 里还没有填这个模型的 key_env")
    if not a.dry_run and not os.environ.get(cfg["key_env"]):
        raise SystemExit(f"环境变量 {cfg['key_env']} 没有设置")
    items = [x for x in plan["per_model"] if a.tier in ("all", x["tier"])]
    lock = ROOT / "runs_ac2" / f".lock_{a.label}"
    lock.parent.mkdir(parents=True, exist_ok=True)
    if not a.dry_run:
        try:
            lock.mkdir()
        except FileExistsError:
            raise SystemExit(f"{a.label} 已有一个进程在运行（或上次异常退出）。确认没有进程在跑之后，删除 {lock} 再启动。")
    counts = dict(done=0, skipped=0, rerun=0, infra_left=0, no_record=0)
    try:
        for it in items:
            sandbox, out = paths(it, a.label)
            name = f"{a.label} {it['tier']} {it['task']} rep{it['rep']}"
            st, aside = state(out), out.with_name(out.name + "__infra1")
            if st == "done":
                counts["skipped"] += 1
                continue
            if st == "infra":
                if aside.exists():                      # 已经重跑过一次，仍是这类故障：留着，不再重跑
                    counts["infra_left"] += 1
                    print(f"{name}：重跑之后仍是接口或基础设施故障，保留现状，请人工查看")
                    continue
                if a.dry_run:
                    print(f"{name}：上次是接口或基础设施故障，将把记录改名留存后重跑一次")
                    continue
                out.rename(aside)
                counts["rerun"] += 1
            if a.dry_run:
                print(f"{name}：将运行（{TIERS[it['tier']]['max_turns']} 轮，{TIERS[it['tier']]['max_tokens']} token）")
                continue
            if out.exists():
                import shutil
                shutil.rmtree(out)                      # 上次中断留下的半截记录（没有 meta.json）
            out.parent.mkdir(parents=True, exist_ok=True)
            launch(cfg, it, sandbox, out, a)
            st = state(out)
            if st == "infra" and not aside.exists():    # 第一次就遇到这类故障：改名留存，立即重跑一次
                out.rename(aside)
                counts["rerun"] += 1
                launch(cfg, it, sandbox, out, a)
                st = state(out)
            counts[dict(infra="infra_left", none="no_record")[st] if st != "done" else "done"] += 1      # 没有留下记录的不算完成
            print(f"{name}：{'完成' if st == 'done' else '接口或基础设施故障' if st == 'infra' else '没有留下记录，请查看'}", flush=True)
    finally:
        if not a.dry_run:
            lock.rmdir()
    print(f"\n{a.label}：本次完成 {counts['done']}，已有记录跳过 {counts['skipped']}，因故障重跑 {counts['rerun']}，故障后保留现状 {counts['infra_left']}"
          + (f"，没有留下记录 {counts['no_record']}（运行框架启动就退出了，下次启动会重跑；请先查原因）" if counts["no_record"] else "") + "。")
    if counts["no_record"]:
        raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("models")
    m.add_argument("--runs", default="runs_ac")
    sub.add_parser("plan")
    r = sub.add_parser("run")
    r.add_argument("--label", required=True)
    r.add_argument("--tier", choices=["main", "supp", "all"], default="all")
    r.add_argument("--srun-args", default="")
    r.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    dict(models=cmd_models, plan=cmd_plan, run=cmd_run)[a.cmd](a)


if __name__ == "__main__":
    main()
