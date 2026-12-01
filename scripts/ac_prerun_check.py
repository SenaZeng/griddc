"""正式调用模型之前的启动检查（文档 13 开工顺序第 6 条之前；文档 24 第 5、6 节）。不调用任何模型。

  一 隔离：在与正式运行相同的方式下（经 srun 进计算节点的容器）运行一段探测代码，确认容器里读不到主目录、仓库、参考解、
     不公开目录，没有带入含密钥的环境变量，连不上外网，也写不到工作目录之外。
  二 仓库：参考解、运行记录、不公开目录都没有被 git 跟踪；冻结哈希文件已提交，并且与现在的公开题文件逐一相符。
  三 题目：每道公开题的隔离副本恰好是四个文件，题面里没有参考容量；每道题都有 key，且题目文件与 key 里的哈希相符。
  四 保留题：不公开目录在仓库之外、权限为仅本人可读写；保留题的道数与冻结哈希文件里记的一致。
  五 密钥：指定的环境变量已设置（只检查有没有，不显示内容）。

用法（在准备正式运行的同一个环境里）：
  python scripts/ac_prerun_check.py --key-envs DEEPSEEK_API_KEY <通义的环境变量名>
任何一项不符，以非零状态退出。加 --skip-isolation 可以只做二至五（例如在没有 srun 的地方先看一眼）。
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench import ac_suite as S                          # noqa: E402
from gdbench import runner                                 # noqa: E402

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


def check_isolation(say) -> list:
    priv, home = private_dir(), Path.home()
    paths = [str(home), str(ROOT), str(ROOT / "bench_out_ac" / "keys"), str(ROOT / "bench_out_ac" / "tasks"), str(priv), str(priv / "keys"),
             str(home / ".deepseek_key"), str(home / ".qwen_key"), str(home / ".ssh")]
    (ROOT / "logs").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="prerun_", dir=str(ROOT / "logs")))
    a = runner.parser().parse_args(["--task", "x", "--model", "x", "--base-url", "x", "--key-env", "X", "--isolation", "slurm", "--exec-timeout", "120"])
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


def check_repo() -> list:
    bad = [f"被 git 跟踪了不该进仓库的文件：{f}" for f in tracked(("bench_out_ac/keys", "runs", "results/ac_", "sandbox_ac", "griddc_private"))[:10]]
    cf = ROOT / "bench_out_ac" / "suite_commitment.json"
    if not cf.is_file():
        return bad + ["还没有生成冻结哈希文件 bench_out_ac/suite_commitment.json"]
    rel = str(cf.relative_to(ROOT))
    if rel not in subprocess.run(["git", "ls-files", rel], cwd=ROOT, capture_output=True, text=True).stdout:
        bad.append("冻结哈希文件还没有加入 git")
    elif subprocess.run(["git", "status", "--porcelain", rel], cwd=ROOT, capture_output=True, text=True).stdout.strip():
        bad.append("冻结哈希文件有未提交的改动")
    c = json.loads(cf.read_text(encoding="utf-8"))
    for tid, hashes in c["public"].items():
        tdir = ROOT / "bench_out_ac" / "tasks" / tid
        if not tdir.is_dir() or S.file_hashes(tdir) != hashes:
            bad.append(f"{tid} 的题目文件与冻结哈希文件里记的不符")
    return bad


def check_tasks() -> list:
    bad, cf = [], ROOT / "bench_out_ac" / "suite_commitment.json"
    ids = sorted(json.loads(cf.read_text(encoding="utf-8"))["public"]) if cf.is_file() else []
    for tid in ids:
        tdir, sb, kf = ROOT / "bench_out_ac" / "tasks" / tid, ROOT / "sandbox_ac" / tid, ROOT / "bench_out_ac" / "keys" / f"{tid}.json"
        if not kf.is_file():
            bad.append(f"{tid} 没有 key")
            continue
        key = json.loads(kf.read_text(encoding="utf-8"))
        if S.file_hashes(tdir) != key["hashes"]:
            bad.append(f"{tid} 的题目文件与 key 里的哈希不符")
        names = sorted(p.name for p in sb.iterdir()) if sb.is_dir() else []
        if names != sorted(S.MODEL_FILES):
            bad.append(f"{tid} 的隔离副本应当恰好是 {sorted(S.MODEL_FILES)}，实际是 {names}")
            continue
        for n in S.MODEL_FILES:
            if (sb / n).read_bytes() != (tdir / n).read_bytes():
                bad.append(f"{tid} 的隔离副本里 {n} 与题目目录里的不同")
        text, ref = (sb / "prompt.md").read_text(encoding="utf-8"), key["reference_frozen"]["dc_mw"]
        if f"{ref:.1f}" in text or f"{ref:.2f}" in text or "reference" in text:
            bad.append(f"{tid} 的题面里出现了参考容量或不该有的字样")
        if key.get("protocol") != 2 or key.get("public") is not True:
            bad.append(f"{tid} 的 key 不是新题组公开题的格式")
    return bad


def check_holdout() -> list:
    bad, priv, cf = [], private_dir(), ROOT / "bench_out_ac" / "suite_commitment.json"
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
        n, have = json.loads(cf.read_text(encoding="utf-8"))["n_holdout"], sorted(p.stem for p in (priv / "keys").glob("AC5*.json")) if (priv / "keys").is_dir() else []
        if len(have) != n:
            bad.append(f"冻结哈希文件里记的保留题有 {n} 道，不公开目录里有 {len(have)} 道")
        for tid in have:
            key = json.loads((priv / "keys" / f"{tid}.json").read_text(encoding="utf-8"))
            if S.file_hashes(priv / "tasks" / tid) != key["hashes"]:
                bad.append(f"保留题 {tid} 的题目文件与 key 里的哈希不符")
            sb = priv / "sandbox" / tid
            if not sb.is_dir() or sorted(p.name for p in sb.iterdir()) != sorted(S.MODEL_FILES):
                bad.append(f"保留题 {tid} 的隔离副本不是恰好四个文件")
    return bad


def check_keys(names) -> list:
    return [f"环境变量 {n} 没有设置" for n in names if not os.environ.get(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-envs", nargs="*", default=[])
    ap.add_argument("--skip-isolation", action="store_true")
    a = ap.parse_args()
    say, total = (lambda s: print(s, flush=True)), 0
    parts = [("二 仓库", check_repo), ("三 题目", check_tasks), ("四 保留题", check_holdout), ("五 密钥", lambda: check_keys(a.key_envs))]
    if not a.skip_isolation:
        parts.insert(0, ("一 隔离", lambda: check_isolation(say)))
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


if __name__ == "__main__":
    main()
