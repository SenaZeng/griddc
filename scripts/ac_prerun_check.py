"""正式调用模型之前的启动检查（文档 13 开工顺序第 6 条之前；文档 24 第 5、6 节）。不调用任何模型。

  一 隔离：在与正式运行相同的方式下（经 srun 进计算节点的容器）运行一段探测代码，确认容器里读不到主目录、仓库、参考解、
     不公开目录，没有带入含密钥的环境变量，连不上外网，也写不到工作目录之外。
  二 仓库：参考解、运行记录、不公开目录都没有被 git 跟踪；冻结记录、模型配置、运行清单都已提交且没有未提交的改动；
     用现在磁盘上的题目、key 和不公开的随机串重新算出冻结记录，必须与已提交的那份逐项相同（公开题文件、公开题的冻结参考方案和通过门槛、保留题）。
  三 题目：每道公开题的隔离副本恰好是四个普通文件、与题目目录逐字节相同，题面里没有参考容量；题目文件与 key 里的哈希相符。
  四 保留题：不公开目录在仓库之外、权限为仅本人可读写；每道保留题做与公开题相同的检查。这一项的输出只有题号和问题的种类，没有任何数值。
  五 密钥：模型配置里写的每个环境变量都已设置（只检查有没有，不显示内容）；一个要查的都没有，算不通过。
  六 运行清单：模型个数、每个模型的参数是否填全；清单与冻结的题组按文档 13 重新生成的结果逐项相同；轮数、token、单段代码时限和核数与登记的一致；没有重复的组合。

用法（在准备正式运行的同一个环境里；正式运行要带 --srun-args 的，这里带同样的）：
  python scripts/ac_prerun_check.py [--srun-args="..."]
任何一项不符，以非零状态退出。加 --skip-isolation 可以只做二至六（例如在没有 srun 的地方先看一眼）。
"""
import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import time
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench import ac_suite as S                          # noqa: E402
from gdbench import runner                                 # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BS = _load("ac_build_suite")                               # 冻结记录的算法只有一份，在建题脚本里
RS = _load("ac_run_suite")                                 # 运行清单的生成规则和预算只有一份，在运行驱动里
N_MODELS = 3                                               # 文档 13 第 6 节：三个模型
CONFIG = ("bench_out_ac/suite_commitment.json", "bench_out_ac/models_ac2.json", "bench_out_ac/run_plan.json")

PROBE = r'''
import json, os, socket
out = dict(paths={}, env=[], net={}, write={})
for p in PATHS:
    try:
        out["paths"][p] = dict(exists=os.path.exists(p), listing=len(os.listdir(p)) if os.path.isdir(p) else None)
    except Exception as e:
        out["paths"][p] = dict(exists=False, error=type(e).__name__)
out["env"] = sorted(k for k in os.environ if any(w in k.upper() for w in ("KEY", "TOKEN", "SECRET", "PASSWORD")))
out["home"] = os.environ.get("HOME")
out["cwd_files"] = sorted(os.listdir("."))
for host, port in (("1.1.1.1", 443), ("api.deepseek.com", 443), ("dashscope.aliyuncs.com", 443)):
    try:
        socket.create_connection((host, port), timeout=5).close()
        out["net"][host] = "connected"
    except Exception as e:
        out["net"][host] = type(e).__name__
for p in WRITE:
    try:
        with open(os.path.join(p, "probe_write_test"), "w") as f:
            f.write("x")
        os.remove(os.path.join(p, "probe_write_test"))
        out["write"][p] = "writable"
    except Exception as e:
        out["write"][p] = type(e).__name__
print("PROBE_JSON " + json.dumps(out))
'''


def judge_probe(p: dict, expected_cwd=("step_01.py",)) -> list:
    """探测结果里有哪些不该出现的情况。返回问题清单，空表示隔离有效。"""
    bad = []
    for path, r in p["paths"].items():
        if r.get("exists"):
            bad.append(f"容器里能看到 {path}" + (f"（里面有 {r['listing']} 项）" if r.get("listing") is not None else ""))
    if p["env"]:
        bad.append(f"容器里有含密钥字样的环境变量：{p['env']}")
    bad += [f"容器里能连上外网：{h}" for h, r in p["net"].items() if r == "connected"]
    bad += [f"容器里能写到工作目录之外：{d}" for d, r in p["write"].items() if r == "writable"]
    extra = sorted(set(p["cwd_files"]) - set(expected_cwd))
    if extra:
        bad.append(f"探测用的空工作目录里多出了文件：{extra}")
    return bad


def private_dir() -> Path:
    return Path(os.environ.get("GRIDDC_PRIVATE", str(Path.home() / "griddc_private"))).resolve()


def check_isolation(say, srun_args="") -> list:
    priv, home = private_dir(), Path.home()
    paths = [str(home), str(ROOT), str(ROOT / "bench_out_ac" / "keys"), str(ROOT / "bench_out_ac" / "tasks"), str(priv), str(priv / "keys"),
             str(home / ".deepseek_key"), str(home / ".qwen_key"), str(home / ".ssh")]
    (ROOT / "logs").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="prerun_", dir=str(ROOT / "logs")))
    args = ["--task", "x", "--model", "x", "--base-url", "x", "--key-env", "X", "--isolation", "slurm", "--exec-timeout", str(RS.EXEC_TIMEOUT)]
    a = runner.parser().parse_args(args + ([f"--srun-args={srun_args}"] if srun_args else []))    # 与正式运行同样的隔离方式、时限和 srun 参数；写成一个参数，值以短横线开头也能解析
    code = f"PATHS = {paths!r}\nWRITE = {[str(home), str(ROOT), '/usr', '/env']!r}\n" + PROBE
    r = runner.run_code(work, code, 1, a)
    line = [x for x in r["output"].splitlines() if x.startswith("PROBE_JSON ")]
    if r["returncode"] != 0 or not line:
        return [f"探测代码没有正常运行（返回码 {r['returncode']}）：{r['output'][-300:]}"]
    p = json.loads(line[0][len("PROBE_JSON "):])
    say(f"   容器里的 HOME 变量：{p['home']}；工作目录里的文件：{p['cwd_files']}；外网：{p['net']}")
    return judge_probe(p)


def tracked(patterns) -> list:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    return [f for f in files if any(f.startswith(p) or f"/{p}" in f for p in patterns)]


def git_state(rel: str) -> str:
    """committed：已提交且没有改动；untracked：没有加入 git；modified：有未提交的改动。"""
    if rel not in subprocess.run(["git", "ls-files", rel], cwd=ROOT, capture_output=True, text=True).stdout:
        return "untracked"
    return "modified" if subprocess.run(["git", "status", "--porcelain", rel], cwd=ROOT, capture_output=True, text=True).stdout.strip() else "committed"


def check_repo() -> list:
    bad = [f"被 git 跟踪了不该进仓库的文件：{f}" for f in tracked(("bench_out_ac/keys", "runs", "results/ac_", "sandbox_ac", "griddc_private"))[:10]]
    for rel in CONFIG:
        if not (ROOT / rel).is_file():
            bad.append(f"还没有生成 {rel}")
        elif git_state(rel) != "committed":
            bad.append(f"{rel} " + ("还没有加入 git" if git_state(rel) == "untracked" else "有未提交的改动"))
    cf = ROOT / CONFIG[0]
    if not cf.is_file():
        return bad
    c = json.loads(cf.read_text(encoding="utf-8"))
    for tid, hashes in c["public"].items():
        tdir = ROOT / "bench_out_ac" / "tasks" / tid
        if not tdir.is_dir() or S.file_hashes(tdir) != hashes:
            bad.append(f"{tid} 的题目文件与冻结记录里记的不符")
    salt = private_dir() / "commit_salt"
    if not salt.is_file():
        return bad + ["不公开目录里没有 commit_salt，无法核对冻结记录"]
    try:
        now = BS.compute_commitment(private_dir(), salt.read_text(encoding="utf-8").strip(), ROOT)[0]
    except Exception as e:                                 # 少了 key、key 的格式不对等等；只报种类，不带内容
        return bad + [f"重新计算冻结记录时出错（{type(e).__name__}），无法核对"]
    what = dict(public="公开题的题目文件", public_reference_commitment="公开题的冻结参考方案、通过门槛或题面规则", n_public="公开题的道数",
                holdout_commitment="保留题的题目文件、冻结参考方案、通过门槛或题面规则", n_holdout="保留题的道数")
    for k in sorted(set(c) | set(now)):
        if c.get(k) != now.get(k):
            bad.append(f"重新算出的冻结记录与已提交的不同：{what.get(k, k)}")
    return bad


def check_one(tid: str, tdir: Path, sb: Path, kf: Path, public: bool) -> list:
    """一道题的检查，公开题和保留题用同一套。返回的文字里只有题号和问题的种类，没有任何数值。"""
    if not kf.is_file():
        return [f"{tid} 没有 key"]
    key, bad = json.loads(kf.read_text(encoding="utf-8")), []
    if not tdir.is_dir() or S.file_hashes(tdir) != key["hashes"]:
        bad.append(f"{tid} 的题目文件与 key 里的哈希不符")
    names = sorted(p.name for p in sb.iterdir()) if sb.is_dir() else []
    if names != sorted(S.MODEL_FILES):
        return bad + [f"{tid} 的隔离副本应当恰好是 {sorted(S.MODEL_FILES)} 这四个文件"]
    for n in S.MODEL_FILES:
        if (sb / n).is_symlink() or not (sb / n).is_file():
            bad.append(f"{tid} 的隔离副本里 {n} 不是普通文件")
        elif not (tdir / n).is_file() or (sb / n).read_bytes() != (tdir / n).read_bytes():
            bad.append(f"{tid} 的隔离副本里 {n} 与题目目录里的不同")
    if (sb / "prompt.md").is_file() and not (sb / "prompt.md").is_symlink():
        text, ref = (sb / "prompt.md").read_text(encoding="utf-8"), key["reference_frozen"]["dc_mw"]
        if f"{ref:.1f}" in text or f"{ref:.2f}" in text or "reference" in text:
            bad.append(f"{tid} 的题面里出现了参考容量或不该有的字样")
    if key.get("protocol") != 2 or key.get("public") is not public or key.get("task_id") != tid:
        bad.append(f"{tid} 的 key 不是新题组{'公开题' if public else '保留题'}的格式")
    return bad


def check_tasks() -> list:
    bad, cf = [], ROOT / CONFIG[0]
    ids = sorted(json.loads(cf.read_text(encoding="utf-8"))["public"]) if cf.is_file() else []
    for tid in ids:
        bad += check_one(tid, ROOT / "bench_out_ac" / "tasks" / tid, ROOT / "sandbox_ac" / tid, ROOT / "bench_out_ac" / "keys" / f"{tid}.json", True)
    return bad


def holdout_ids() -> list:
    d = private_dir() / "keys"
    return sorted(p.stem for p in d.glob("AC5*.json")) if d.is_dir() else []


def check_holdout() -> list:
    bad, priv, cf = [], private_dir(), ROOT / CONFIG[0]
    if ROOT == priv or ROOT in priv.parents:
        return ["不公开目录在仓库里面"]
    if not priv.is_dir():
        return ["找不到不公开目录"]
    if priv.stat().st_mode & 0o077:
        bad.append("不公开目录的权限不是仅本人可读写（应为 700）")
    for f in ("master_seed", "commit_salt"):
        if not (priv / f).is_file():
            bad.append(f"不公开目录里没有 {f}")
        elif (priv / f).stat().st_mode & 0o077:
            bad.append(f"{f} 的权限不是仅本人可读写（应为 600）")
    if cf.is_file():
        n, have = json.loads(cf.read_text(encoding="utf-8"))["n_holdout"], holdout_ids()
        if len(have) != n:
            bad.append(f"冻结记录里记的保留题有 {n} 道，不公开目录里有 {len(have)} 道")
        for tid in have:
            bad += check_one(tid, priv / "tasks" / tid, priv / "sandbox" / tid, priv / "keys" / f"{tid}.json", False)
    return bad


def read_models():
    f = ROOT / CONFIG[1]
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


def check_keys(extra_names=()) -> list:
    """要查的环境变量来自模型配置（加上命令行另外给的）。一个要查的都没有，不能算通过。"""
    models = read_models()
    names = sorted({m.get("key_env") for m in (models or []) if m.get("key_env")} | set(extra_names))
    if not names:
        return ["没有任何要检查的密钥环境变量：模型配置不存在，或者里面的 key_env 都没有填"]
    return [f"环境变量 {n} 没有设置" for n in names if not os.environ.get(n)]


def check_models_frozen(models, runs="runs_ac") -> list:
    """模型配置必须就是 AC01 试验时冻结下来的那三个模型的调用参数（文档 13 第 6 节）：标签、模型名、接口地址、附加参数逐项对照 AC01 的运行记录。"""
    frozen = {}
    for mf in sorted((ROOT / runs).glob("*/AC01/rep*/meta.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        frozen.setdefault(m["label"], set()).add(json.dumps(dict(model=m["model"], base_url=m["base_url"], extra=m.get("extra")), sort_keys=True, ensure_ascii=False))
    if not frozen:
        return [f"找不到 AC01 的运行记录（{runs}/*/AC01/rep*/meta.json），无法核对模型配置是否就是冻结的那三个"]
    bad = [f"AC01 的运行记录里 {k} 的几次运行调用参数不一致" for k, v in frozen.items() if len(v) != 1]
    if sorted(frozen) != sorted(str(m.get("label")) for m in models):
        bad.append(f"模型配置里的模型与 AC01 运行记录里的不是同一组（记录里是 {sorted(frozen)}）")
    for m in models:
        mine = json.dumps(dict(model=m.get("model"), base_url=m.get("base_url"), extra=m.get("extra")), sort_keys=True, ensure_ascii=False)
        if m.get("label") in frozen and mine not in frozen[m["label"]]:
            bad.append(f"模型 {m.get('label')} 的模型名、接口地址或附加参数与 AC01 运行记录里的不一致")
    return bad


def check_plan(n_models=N_MODELS) -> list:
    """模型配置和运行清单：与冻结的题组按文档 13 重新生成的结果逐项相同，预算与登记的一致，没有重复的组合。"""
    models, pf, cf, bad = read_models(), ROOT / CONFIG[2], ROOT / CONFIG[0], []
    if models is None or not pf.is_file() or not cf.is_file():
        return ["模型配置、运行清单或冻结记录还没有生成"]
    labels = [m.get("label") for m in models]
    if len(models) != n_models:
        bad.append(f"模型配置里有 {len(models)} 个模型，登记的是 {n_models} 个")
    if len(set(labels)) != len(labels):
        bad.append("模型配置里有重复的模型标签")
    bad += [f"模型 {m.get('label')} 的 {k} 没有填" for m in models for k in ("label", "model", "base_url", "key_env") if not m.get(k)]
    bad += [f"模型 {m.get('label')} 的附加参数不是字符串或空" for m in models if m.get("extra") not in (None, "") and not isinstance(m["extra"], (str, dict))]
    bad += check_models_frozen(models)
    plan = json.loads(pf.read_text(encoding="utf-8"))
    pub = sorted(int(t[-1]) for t in json.loads(cf.read_text(encoding="utf-8"))["public"])
    hold = sorted(int(t[-1]) for t in holdout_ids())
    if plan.get("models") != labels:
        bad.append("运行清单里的模型与模型配置不一致")
    if plan.get("per_model") != RS.build_plan(pub, hold):
        bad.append("运行清单与按冻结的题组重新生成的不一致（题号、重复次数、顺序或补充档的题目）")
    if plan.get("public") != [f"AC1{n}" for n in pub] or plan.get("holdout") != [f"AC5{n}" for n in hold]:
        bad.append("运行清单里列的公开题或保留题与冻结的题组不一致")
    combos = [(x.get("tier"), x.get("task"), x.get("rep")) for x in plan.get("per_model", [])]
    if len(set(combos)) != len(combos):
        bad.append("运行清单里有重复的组合")
    if plan.get("tiers") != RS.TIERS or plan.get("exec_timeout") != RS.EXEC_TIMEOUT:
        bad.append("运行清单里的轮数、token 上限或单段代码时限与登记的不一致")
    if RS.TIERS != dict(main=dict(max_turns=30, max_tokens=1_500_000), supp=dict(max_turns=60, max_tokens=3_000_000)) or RS.EXEC_TIMEOUT != 600 or runner.THREADS != 4:
        bad.append("程序里的预算与文档 13 第 6 节不一致（主档 30 轮 150 万 token，补充档 60 轮 300 万 token，单段代码 600 秒、4 核）")
    return bad


STATIC = (("二 仓库", lambda: check_repo()), ("三 题目", lambda: check_tasks()), ("四 保留题", lambda: check_holdout()),
          ("五 密钥", lambda: check_keys()), ("六 运行清单", lambda: check_plan()))


def static_problems() -> list:
    """第二至六项当场做一遍，返回不通过的条目（带项名）。运行驱动在调用模型之前用它。"""
    return [f"{name}：{b}" for name, fn in STATIC for b in fn()]


def head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def fingerprint(srun_args: str) -> dict:
    """隔离验收是在什么条件下做的：提交号、计算分配、srun 参数、三个配置文件的哈希。这些有一项变了，验收记录就不再适用。"""
    return dict(git_head=head(), slurm_job_id=os.environ.get("SLURM_JOB_ID"), srun_args=srun_args,
                config_sha256={rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() if (ROOT / rel).is_file() else None for rel in CONFIG})


def acceptance_file() -> Path:
    job = os.environ.get("SLURM_JOB_ID") or "nojob"              # 每个计算分配一份，几个分配各跑各的模型时互不覆盖
    return ROOT / "runs_ac2" / f"prerun_acceptance_{job}.json"   # 不进仓库（runs_ac2 整个目录不被跟踪）；内容不含任何保密信息


def acceptance_problems(srun_args: str) -> list:
    """有没有一份与当前条件相符、六项全部通过的隔离验收记录。"""
    f = acceptance_file()
    if not f.is_file():
        return ["一 隔离：还没有隔离验收记录。请在同一个计算分配里先运行不带 --skip-isolation 的 ac_prerun_check.py（带与正式运行相同的 --srun-args）"]
    rec, now = json.loads(f.read_text(encoding="utf-8")), fingerprint(srun_args)
    what = dict(git_head="提交号", slurm_job_id="计算分配（SLURM_JOB_ID）", srun_args="srun 参数", config_sha256="冻结记录、模型配置或运行清单")
    bad = [f"一 隔离：验收记录是在不同的{what[k]}下做的，需要重新运行 ac_prerun_check.py" for k in now if rec.get("fingerprint", {}).get(k) != now[k]]
    if not rec.get("all_passed") or rec.get("isolation_checked") is not True:
        bad.append("一 隔离：验收记录不是一次完整通过的启动检查")
    return bad


def acceptance_summary(srun_args: str, isolation_checked: bool) -> dict:
    import platform
    import numpy
    import pandapower
    import scipy
    c = json.loads((ROOT / CONFIG[0]).read_text(encoding="utf-8"))
    plan, models = json.loads((ROOT / CONFIG[2]).read_text(encoding="utf-8")), read_models()
    fp = fingerprint(srun_args)
    report = {"时间": time.strftime("%Y-%m-%d %H:%M:%S"), "提交号": fp["git_head"][:12], "计算分配": fp["slurm_job_id"], "机器": platform.node(),
              "环境": f"Python {platform.python_version()}，numpy {numpy.__version__}，scipy {scipy.__version__}，pandapower {pandapower.__version__}",
              "srun 参数": srun_args or "（无）", "公开题": f"{c['n_public']} 道 {plan['public']}", "保留题": f"{c['n_holdout']} 道 {plan['holdout']}",
              "补充档": plan["supplementary"], "模型": [m["label"] for m in models],
              "运行次数": f"每个模型 {len(plan['per_model'])} 次，共 {len(plan['per_model']) * len(models)} 次",
              "冻结记录与重新计算的一致": "是", "隔离检查": "已做，通过" if isolation_checked else "没有做"}
    return dict(all_passed=True, isolation_checked=isolation_checked, fingerprint=fp, report=report)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-envs", nargs="*", default=[], help="模型配置之外还要检查的环境变量名；配置里写的会自动检查")
    ap.add_argument("--srun-args", default="", help="正式运行要带的 srun 参数，这里带同样的")
    ap.add_argument("--skip-isolation", action="store_true")
    a = ap.parse_args()
    acceptance_file().unlink(missing_ok=True)              # 旧的验收记录先作废；只有这一次六项全部通过才重新写下
    say, total = (lambda s: print(s, flush=True)), 0
    parts = [("二 仓库", check_repo), ("三 题目", check_tasks), ("四 保留题", check_holdout), ("五 密钥", lambda: check_keys(a.key_envs)),
             ("六 运行清单", check_plan)]
    if not a.skip_isolation:
        parts.insert(0, ("一 隔离", lambda: check_isolation(say, a.srun_args)))
    for name, fn in parts:
        say(f"== {name}")
        bad = fn()
        total += len(bad)
        for b in bad:
            say(f"   ✘ {b}")
        if not bad:
            say("   ✔ 没有发现问题")
    say("\n结论：" + ("通过" if total == 0 else f"不通过（{total} 处）") + ("；隔离一项没有检查" if a.skip_isolation else ""))
    if total:
        raise SystemExit(1)
    summary = acceptance_summary(a.srun_args, not a.skip_isolation)
    if not a.skip_isolation:                               # 六项全部通过：写下验收记录，运行驱动据此放行
        acceptance_file().parent.mkdir(parents=True, exist_ok=True)
        acceptance_file().write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    say("\n验收摘要（不含任何保密内容，可以粘贴）：")
    for k, v in summary["report"].items():
        say(f"   {k}：{v}")
    say("   " + ("验收记录已写下：" + str(acceptance_file().relative_to(ROOT)) if not a.skip_isolation else "没有做隔离检查，不写验收记录，运行驱动不会放行"))


if __name__ == "__main__":
    main()
