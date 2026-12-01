"""新题组的正式运行（文档 13 第 6、9 节）：生成运行清单，并按清单逐个调用运行框架。只有 run 子命令会调用模型。

  models             从 AC01 的运行记录里取出三个模型当时的调用参数，写成 bench_out_ac/models_ac2.json（密钥所在的环境变量名由你补上，只写名字）
  plan               按文档 13 生成运行清单 bench_out_ac/run_plan.json：每个模型主档（公开题每题 3 次、保留题每题 2 次），补充档（至多 4 道公开题、每题 2 次）
  run --label L      执行某一个模型的清单：先主档后补充档，一次一个，已有记录的跳过；同一个模型不允许两个进程同时跑
                     加 --dry-run 只显示会做什么，不调用模型

预算（文档 13 第 6 节）：主档 30 轮、150 万 token；补充档 60 轮、300 万 token；单段代码都是 600 秒、4 核。
接口或基础设施故障造成的运行：不计入、原样保留（目录改名留存）、重跑一次；重跑仍是这类故障的，留着不再重跑，报告出来。
记录目录在、但不是一份完整的结束记录（没有 meta.json，或 meta.json 不完整、与清单不符、运行框架的返回码不是 0）：
  一律原样保留，不删除、不改名、不自动重跑，程序以非零状态退出，等人工核查。
  运行框架是先建记录目录、再调用模型接口的，所以目录在就不能排除模型已经被调用过；目录不在则可以确定没有调用过，下次启动照常运行。
  resolve --label L --tier T --task ID --rep N --reason "..."   核查确属基础设施故障后登记（占用该项唯一的重跑名额）；查不清的不登记，该项记为没有有效结果
公开题的运行记录在 runs_ac2/；保留题的隔离副本和运行记录都在仓库之外的不公开目录里。
run 在第一次调用模型之前强制做启动检查：scripts/ac_prerun_check.py 的全部静态检查当场重做一遍，并要求有一份
与当前提交、当前计算分配、当前 srun 参数相符的隔离验收记录（由不带 --skip-isolation 的 ac_prerun_check.py 通过后写下）。不通过就不调用模型。
"""
import argparse
import getpass
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIERS = dict(main=dict(max_turns=30, max_tokens=1_500_000), supp=dict(max_turns=60, max_tokens=3_000_000))
EXEC_TIMEOUT = 600
REPS = dict(public=3, holdout=2, supp=2)
SUPP_FIRST, SUPP_SUBSTITUTE, SUPP_MAX = (1, 3, 4, 6), (2, 7, 5), 4       # 补充档的选题顺序和替补顺序（题目表的行号），文档 13 第 6 节
INFRA = ("api", "api_response", "exec_infra")
STOP_REASONS = ("submitted", "max_turns", "token_budget", "error")       # 运行框架正常写下结束记录时的四种结束方式
META_KEYS = ("task", "label", "rep", "model", "protocol", "max_turns", "max_tokens", "turns", "started", "wall_seconds", "stop_reason")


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


def exit_file(out: Path) -> Path:
    """驱动程序在运行框架退出之后记下返回码的文件，放在记录目录旁边（运行框架要求记录目录事先不存在，所以不能放在里面）。"""
    return out.with_name(f".exit_{out.name}.json")


def meta_problem(out: Path, item=None, label=None):
    """meta.json 是不是一份完整的、属于这一项的结束记录。完整返回 None，否则返回原因。"""
    try:
        m = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    except Exception:
        return "meta.json 读不出来"
    if not isinstance(m, dict):
        return "meta.json 不是一份记录"
    missing = [k for k in META_KEYS if m.get(k) is None]
    if missing:
        return f"meta.json 缺少 {missing}"
    if m["stop_reason"] not in STOP_REASONS:
        return f"结束方式 {m['stop_reason']!r} 不是运行框架会写下的四种之一"
    if m["stop_reason"] == "error" and not m.get("error_kind"):
        return "以出错结束但没有记下出错的来源"
    if item is not None:
        t = TIERS[item["tier"]]
        want = dict(task=item["task"], label=label, rep=item["rep"], protocol=2, max_turns=t["max_turns"], max_tokens=t["max_tokens"])
        diff = [k for k, v in want.items() if m.get(k) != v]
        if diff:
            return f"meta.json 的 {diff} 与运行清单里的这一项不符"
    ef = exit_file(out)
    if ef.is_file():
        try:
            rc = json.loads(ef.read_text(encoding="utf-8")).get("returncode")
        except Exception:
            return "返回码记录读不出来"
        if rc != 0:
            return f"运行框架的返回码是 {rc}"
    return None


def state(out: Path, item=None, label=None) -> str:
    """none：没有记录目录（运行框架没有走到建目录那一步，模型没有被调用过）；
    done：有一份完整的结束记录；infra：完整的结束记录，结束方式是接口或基础设施故障；
    incomplete：目录在，但没有 meta.json，或 meta.json 不完整、与清单不符、返回码不是 0。不能排除模型已被调用，一律等人工核查。"""
    if not out.exists():
        return "none"
    if not (out / "meta.json").is_file() or meta_problem(out, item, label):
        return "incomplete"
    m = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    return "infra" if m["stop_reason"] == "error" and m.get("error_kind") in INFRA else "done"


def why_incomplete(out: Path, item=None, label=None) -> str:
    return "没有 meta.json" if not (out / "meta.json").is_file() else meta_problem(out, item, label)


def launch(cfg, item, sandbox, out, a):
    t = TIERS[item["tier"]]
    cmd = [sys.executable, "-m", "gdbench.runner", "--task", str(sandbox), "--model", cfg["model"], "--label", cfg["label"], "--base-url", cfg["base_url"],
           "--key-env", cfg["key_env"], "--rep", str(item["rep"]), "--out", str(out), "--isolation", "slurm", "--protocol", "2",
           "--max-turns", str(t["max_turns"]), "--max-tokens", str(t["max_tokens"]), "--exec-timeout", str(EXEC_TIMEOUT)]
    if cfg.get("extra"):
        cmd += ["--extra", cfg["extra"] if isinstance(cfg["extra"], str) else json.dumps(cfg["extra"], ensure_ascii=False)]
    if a.srun_args:
        cmd += [f"--srun-args={a.srun_args}"]            # 写成一个参数：值以短横线开头时，分开写会被下层的命令行解析当成另一个选项

    def finish(rc):
        if out.exists():                                 # 返回码记在记录目录旁边；目录都没建起来时不记（模型没有被调用过，下次照常运行）
            exit_file(out).write_text(json.dumps(dict(returncode=rc, at=time.strftime("%Y-%m-%d %H:%M:%S"))), encoding="utf-8")
        return rc
    if item["public"]:
        return finish(subprocess.run(cmd, cwd=ROOT).returncode)
    logf = private_dir() / "logs" / f"run_{cfg['label']}_{item['tier']}_{item['task']}_rep{item['rep']}.log"     # 保留题的输出不上屏幕，写到不公开目录里
    logf.parent.mkdir(parents=True, exist_ok=True)
    with open(logf, "a", encoding="utf-8") as fh:
        fh.write(f"\n== {time.strftime('%Y-%m-%d %H:%M:%S')} 启动\n")
        fh.flush()
        return finish(subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT).returncode)


def _prerun():
    spec = importlib.util.spec_from_file_location("ac_prerun_check", Path(__file__).resolve().parent / "ac_prerun_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.ROOT = ROOT
    return mod


def startup_gate(a) -> list:
    """调用模型之前的启动检查。返回不通过的原因；空表示通过。静态检查当场重做；隔离探测不重做，核对验收记录。"""
    pc = _prerun()
    return pc.static_problems() + pc.acceptance_problems(a.srun_args)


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
    gate = startup_gate(a)
    if gate:
        print("启动检查没有通过" + ("（空跑，只列出；实跑时会在调用模型之前退出）：" if a.dry_run else "，不调用模型："))
        for g in gate:
            print("  ", g)
        if not a.dry_run:
            raise SystemExit(1)
    else:
        print("启动检查通过（静态检查当场重做；隔离验收记录与当前提交、计算分配、srun 参数相符）。")
    lock = ROOT / "runs_ac2" / f".lock_{a.label}"
    lock.parent.mkdir(parents=True, exist_ok=True)
    if not a.dry_run:
        try:
            lock.mkdir()
        except FileExistsError:
            raise SystemExit(f"{a.label} 已有一个进程在运行（或上次异常退出）。确认没有进程在跑之后，删除 {lock} 再启动。")
    counts = dict(done=0, skipped=0, rerun=0, infra_left=0, incomplete=0)
    stop = None
    try:
        for it in items:
            sandbox, out = paths(it, a.label)
            name = f"{a.label} {it['tier']} {it['task']} rep{it['rep']}"
            st, aside = state(out, it, a.label), out.with_name(out.name + "__infra1")
            if st == "done":
                counts["skipped"] += 1
                continue
            if st == "incomplete":                      # 不删、不改名、不自动重跑
                counts["incomplete"] += 1
                print(f"{name}：已有记录目录但不是完整的结束记录（{why_incomplete(out, it, a.label)}）。原样保留，不自动重跑。"
                      "核查原因后，确属基础设施故障的用 resolve 子命令登记")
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
                exit_file(out).unlink(missing_ok=True)
                counts["rerun"] += 1
            if a.dry_run:
                print(f"{name}：将运行（{TIERS[it['tier']]['max_turns']} 轮，{TIERS[it['tier']]['max_tokens']} token）")
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            exit_file(out).unlink(missing_ok=True)      # 上一次留下的返回码记录不属于这一次
            rc = launch(cfg, it, sandbox, out, a)
            st = state(out, it, a.label)
            if st == "infra" and not aside.exists():    # 第一次就遇到这类故障：改名留存，立即重跑一次
                out.rename(aside)
                exit_file(out).unlink(missing_ok=True)
                counts["rerun"] += 1
                rc = launch(cfg, it, sandbox, out, a)
                st = state(out, it, a.label)
            if st in ("done", "infra"):
                counts["done" if st == "done" else "infra_left"] += 1
                print(f"{name}：{'完成' if st == 'done' else '接口或基础设施故障'}", flush=True)
                continue
            # 运行框架退出了却没有留下完整的结束记录：不算完成，立即停下，后面的不再启动（同样的问题多半会重复出现）
            counts["incomplete"] += 1
            stop = (f"{name}：运行框架退出（返回码 {rc}），" + ("没有建立记录目录，模型没有被调用过；查明原因后重新启动即可。" if st == "none" else
                    f"留下的不是完整的结束记录（{why_incomplete(out, it, a.label)}）。原样保留，不自动重跑。") + "已停止。")
            print(stop, flush=True)
            break
    finally:
        if not a.dry_run:
            lock.rmdir()
    print(f"\n{a.label}：本次完成 {counts['done']}，已有记录跳过 {counts['skipped']}，因故障重跑 {counts['rerun']}，故障后保留现状 {counts['infra_left']}"
          + (f"，记录不完整待核查 {counts['incomplete']}" if counts["incomplete"] else "") + "。")
    if stop or counts["incomplete"] or (gate and a.dry_run):
        raise SystemExit(1)


def cmd_resolve(a):
    """把一份不完整的记录登记为基础设施故障。登记后这份记录改名留存，该项按"重跑一次"处理；每项只有一次。"""
    plan = json.loads((ROOT / "bench_out_ac" / "run_plan.json").read_text(encoding="utf-8"))
    it = next((x for x in plan["per_model"] if x["tier"] == a.tier and x["task"] == a.task and x["rep"] == a.rep), None)
    if it is None or a.label not in plan["models"]:
        raise SystemExit("运行清单里没有这一项")
    if len(a.reason.strip()) < 10:
        raise SystemExit("请用 --reason 写明核查到的原因（例如：登录节点会话断开，时间，依据）")
    _, out = paths(it, a.label)
    aside = out.with_name(out.name + "__infra1")
    if state(out, it, a.label) != "incomplete":
        raise SystemExit(f"这一项现在的状态是 {state(out, it, a.label)}，不是「记录不完整」，不需要登记")
    if aside.exists():
        raise SystemExit("这一项已经用过唯一的一次重跑名额，记录保持原样，不再重跑")
    (out / "resolution.json").write_text(json.dumps(dict(decided="infrastructure_failure", reason=a.reason, by=getpass.getuser(),
                                                          at=time.strftime("%Y-%m-%d %H:%M:%S")), ensure_ascii=False, indent=1), encoding="utf-8")
    ef = exit_file(out)
    if ef.is_file():                                     # 返回码记录跟着这份记录一起留存
        (out / "driver_exit.json").write_text(ef.read_text(encoding="utf-8"), encoding="utf-8")
        ef.unlink()
    out.rename(aside)
    print(f"{a.label} {a.tier} {a.task} rep{a.rep}：已登记为基础设施故障，记录留存为 {aside.name}。下次 run 会重跑这一项一次。")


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
    v = sub.add_parser("resolve")
    v.add_argument("--label", required=True)
    v.add_argument("--tier", choices=["main", "supp"], required=True)
    v.add_argument("--task", required=True)
    v.add_argument("--rep", type=int, required=True)
    v.add_argument("--reason", required=True)
    a = ap.parse_args()
    dict(models=cmd_models, plan=cmd_plan, run=cmd_run, resolve=cmd_resolve)[a.cmd](a)


if __name__ == "__main__":
    main()
