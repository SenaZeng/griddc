"""探底试测循环：让一个模型在隔离目录里做一道题，全程记录。

对所有模型使用同一套提示词和同一个工具，接口为通用的 chat/completions 格式。
模型只有两个动作：run_python（在题目目录里运行一段 Python）和 submit（声明已写好 answer.json）。
判分不在这里做：本程序不读取标准答案，运行结束后用 gdbench.score_runs 在容器之外判分。

用法示例：
  export DEEPSEEK_API_KEY=...
  python -m gdbench.runner --task sandbox/T01 --model deepseek-v4-pro \
      --base-url https://api.deepseek.com --key-env DEEPSEEK_API_KEY --rep 1
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SYSTEM = """你在一个隔离的工作目录里完成一道电力系统计算题。

- 工作目录是当前目录，里面有题面 `prompt.md` 和数据文件。请先阅读题面。
- 你可以调用 `run_python` 运行 Python 代码。可用的库：pandapower、numpy、scipy、pandas、networkx。没有网络，不能安装其他库。
- 每次调用是一个独立的进程，变量不会保留；需要保留的内容请写入文件。单次运行限时 {exec_timeout} 秒。
- 每次调用的代码会以 `step_NN.py` 的名字保存在工作目录里，这些只是调用记录。如需在代码中启动子进程，解释器是 `python`。
- 按题面要求把答案写入当前目录的 `answer.json`，然后调用 `submit` 结束。提交后不能再修改。
- 你最多可以进行 {max_turns} 轮，每次工具返回的末尾会告诉你还剩几轮。轮数用完时没有 `answer.json` 就算没有作答，请留出余量。"""

# 协议 2（文档 13 第 5、7 节，用于新的交流题组）：允许声明"没有找到合规方案"；每轮结束后保存答案快照。
# 协议 1 的文字和行为保持原样，直流 12 题和 AC01 的历史运行都是协议 1。
SYSTEM_V2 = SYSTEM.replace("轮数用完时没有 `answer.json` 就算没有作答，请留出余量。",
                           "轮数用完时以当时的 `answer.json` 为准；没有这个文件记为没有留下答案。请留出余量。")
assert SYSTEM_V2 != SYSTEM
REMIND = {1: "\n\n[只剩 {left} 轮。请现在把答案写入 answer.json 并调用 submit。]",
          2: "\n\n[只剩 {left} 轮。请现在写入答案，或声明没有找到合规方案，然后调用 submit。]"}
SNAP_LIMIT = 1_000_000      # 快照只保存不超过这个字节数的答案文件

TOOLS = [
    {"type": "function", "function": {
        "name": "run_python",
        "description": "在工作目录中运行一段 Python 代码，返回标准输出和标准错误。",
        "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "完整的 Python 源代码"}},
                       "required": ["code"]}}},
    {"type": "function", "function": {
        "name": "submit",
        "description": "声明 answer.json 已经写好，结束本题。",
        "parameters": {"type": "object", "properties": {}}}},
]

OUT_LIMIT = 6000


def clip(text: str, limit: int = OUT_LIMIT) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half] + f"\n...（中间省略 {len(text) - limit} 个字符）...\n" + text[-half:]


def ensure_rootfs(rootfs: Path):
    """搭一个几乎空的目录作为容器的根：系统库通过只读挂载 /usr 提供。"""
    if (rootfs / "usr").exists():
        return
    for d in ("usr", "etc", "proc", "sys", "dev", "tmp", "var/tmp", "work", "env"):
        (rootfs / d).mkdir(parents=True, exist_ok=True)
    for link, target in (("bin", "usr/bin"), ("sbin", "usr/sbin"), ("lib", "usr/lib"), ("lib64", "usr/lib64")):
        if not (rootfs / link).exists():
            os.symlink(target, rootfs / link)
    for f in ("passwd", "group", "resolv.conf", "hosts", "localtime"):
        (rootfs / "etc" / f).touch()


SANDBOX_SH = str(Path(__file__).resolve().parents[1] / "scripts" / "sandbox_exec.sh")


THREADS = 4          # 每段代码可用的计算线程数；isolation=slurm 时同时向 srun 申请这么多核


def exec_command(workdir: Path, script: str, isolation: str, rootfs: Path, env_prefix: Path, srun_args: str = "", limit: int = 600):
    """none：直接运行（只用于测试）。singularity：在本机的容器里运行。
    slurm：经 srun 在计算节点的容器里运行；计算节点没有外网，容器里没有密钥、主目录和其他题目。"""
    if isolation == "none":
        return [sys.executable, script]
    inner = ["bash", SANDBOX_SH, str(env_prefix), str(workdir), script, str(limit), str(THREADS)]
    if isolation == "slurm":
        return ["srun", "-n1", "-c", str(THREADS), "-Q", "--export=PATH,USER"] + srun_args.split() + inner
    return inner


def run_code(workdir: Path, code: str, step: int, a) -> dict:
    name = f"step_{step:02d}.py"
    (workdir / name).write_text(code, encoding="utf-8")
    cmd = exec_command(workdir, name, a.isolation, Path(a.rootfs), Path(a.env_prefix), getattr(a, "srun_args", ""), a.exec_timeout)
    # 容器内的限时才是规定的限时；外层只是兜底，留出 Slurm 启动和容器初始化的时间
    outer = a.exec_timeout + (0 if a.isolation == "none" else 180)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=outer,
                           env=dict(os.environ, PYTHONWARNINGS="ignore", OMP_NUM_THREADS="4",
                                    SINGULARITYENV_PREPEND_PATH="/env/bin",   # 让 python 指向题目环境，而不是系统自带的旧版本
                                    SINGULARITYENV_PYTHONWARNINGS="ignore", SINGULARITYENV_OMP_NUM_THREADS="4",
                                    SINGULARITYENV_OPENBLAS_NUM_THREADS="4", SINGULARITYENV_MKL_NUM_THREADS="4"))
        code_, out, err, timed_out = p.returncode, p.stdout, p.stderr, p.returncode in (124, 137) and a.isolation != "none"
        if timed_out:
            err = (err + "\n" if err.strip() else "") + f"运行超过 {a.exec_timeout} 秒，已终止。"
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        code_, err, timed_out = -1, f"运行超过 {a.exec_timeout} 秒，已终止。", True
    text = out + (("\n[stderr]\n" + err) if err.strip() else "")
    return dict(script=name, returncode=code_, timed_out=timed_out, seconds=round(time.time() - t0, 2),
                output=clip(text if text.strip() else "（没有输出）"))


def chat(a, messages: list) -> dict:
    """调用一次模型接口，返回完整的响应 JSON。失败时退避重试。"""
    body = dict(model=a.model, messages=messages, tools=TOOLS)
    body.update(json.loads(a.extra) if a.extra else {})
    req = urllib.request.Request(a.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + os.environ[a.key_env]})
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=a.api_timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}"
            if e.code in (400, 401, 403, 404):   # 请求本身有问题，重试无益
                break
        except Exception as e:  # 网络超时等
            last = repr(e)
        time.sleep(5 * 2 ** attempt)
    raise RuntimeError(f"模型接口调用失败：{last}")


def run(a, chat_fn=chat) -> dict:
    if chat_fn is chat and not os.environ.get(a.key_env):
        raise SystemExit(f"环境变量 {a.key_env} 是空的。先在当前窗口里设置密钥，再启动。")
    task = Path(a.task).resolve()
    out = Path(a.out or f"runs/{a.label or a.model}/{task.name}/rep{a.rep}").resolve()
    if out.exists():
        raise SystemExit(f"{out} 已存在。每次运行使用新的目录，不覆盖旧记录。")
    work = out / "work"
    shutil.copytree(task, work)          # 每次运行一份全新的题目副本，互不可见
    proto = int(getattr(a, "protocol", 1))
    messages = [dict(role="system", content=(SYSTEM_V2 if proto == 2 else SYSTEM).format(exec_timeout=a.exec_timeout, max_turns=a.max_turns)),
                dict(role="user", content="请开始。题面在 `prompt.md`。")]
    try:
        import pandapower
        ppv = pandapower.__version__
    except Exception:
        ppv = None
    m = dict(pandapower=ppv, runner_version=3 if proto == 1 else 4, protocol=proto, max_tokens=a.max_tokens, exec_threads=THREADS, exec_node=os.environ.get("SLURM_JOB_NODELIST"), task=task.name, model=a.model, label=a.label or a.model, rep=a.rep, base_url=a.base_url, extra=a.extra,
             isolation=a.isolation, max_turns=a.max_turns, exec_timeout=a.exec_timeout, started=time.strftime("%Y-%m-%d %H:%M:%S"),
             turns=0, tool_calls=0, python_runs=0, python_errors=0, python_timeouts=0, bad_tool_calls=0,
             prompt_tokens=0, completion_tokens=0, cached_tokens=0, submitted=False, stop_reason=None)
    log = open(out / "transcript.jsonl", "w", encoding="utf-8")
    t0, step = time.time(), 0
    stage = "harness"
    snaps, last_sha = [], None

    def snapshot():
        """一轮结束后记下答案文件的状态。副本放在工作目录之外（模型看不到），不向模型反馈任何信息。"""
        nonlocal last_sha
        if proto != 2:
            return
        f = work / "answer.json"
        rec = dict(turn=m["turns"], exists=False, sha256=None, bytes=None, prompt_tokens=m["prompt_tokens"], completion_tokens=m["completion_tokens"],
                   seconds=round(time.time() - t0, 1))
        if f.is_file() and not f.is_symlink():
            size = f.stat().st_size
            rec.update(exists=True, bytes=size)
            if size <= SNAP_LIMIT:
                data = f.read_bytes()
                rec["sha256"] = hashlib.sha256(data).hexdigest()
                if rec["sha256"] != last_sha:              # 内容没变就不重复存，只记哈希
                    (out / "snapshots").mkdir(exist_ok=True)
                    (out / "snapshots" / f"turn_{m['turns']:02d}.json").write_bytes(data)
                last_sha = rec["sha256"]
        snaps.append(rec)
    try:
        while m["turns"] < a.max_turns:
            if m["prompt_tokens"] + m["completion_tokens"] > a.max_tokens:
                m["stop_reason"] = "token_budget"
                break
            stage = "api"                                   # 记下当前在做什么，出错时据此区分来源（协议 2 的判分要用）
            resp = chat_fn(a, messages)
            stage = "api_response"
            _ = resp["choices"][0]["message"]
            stage = "harness"
            m["turns"] += 1
            m["model_reported"] = resp.get("model", m.get("model_reported"))   # 接口实际返回的模型标识
            u = resp.get("usage") or {}
            m["prompt_tokens"] += u.get("prompt_tokens", 0)
            m["completion_tokens"] += u.get("completion_tokens", 0)
            m["cached_tokens"] += (u.get("prompt_cache_hit_tokens") or (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
            msg = resp["choices"][0]["message"]
            messages.append(msg)          # 原样回传（含思考内容字段），部分接口要求如此
            log.write(json.dumps(dict(turn=m["turns"], message=msg, usage=u), ensure_ascii=False) + "\n")
            calls = msg.get("tool_calls") or []
            if not calls:
                snapshot()
                if m["turns"] < a.max_turns:   # 没有调用工具也没有提交：提醒一次后继续
                    messages.append(dict(role="user", content="请继续。完成后把答案写入 answer.json 并调用 submit。"))
                    continue
                break
            for c in calls:
                m["tool_calls"] += 1
                fn = c["function"]["name"]
                if fn == "submit":
                    m["submitted"] = True
                    ans = work / "answer.json"
                    m["answer_sha256_at_submit"] = hashlib.sha256(ans.read_bytes()).hexdigest() if ans.is_file() and not ans.is_symlink() else None
                    break                                  # 提交之后立即结束，同一次回复里排在后面的调用不再执行
                elif fn == "run_python":
                    try:
                        code = json.loads(c["function"]["arguments"])["code"]
                        assert isinstance(code, str)
                    except Exception:
                        m["bad_tool_calls"] += 1
                        result = "调用格式错误：参数必须是 JSON 对象，且含字符串字段 code。"
                    else:
                        step += 1
                        stage = "exec_infra"
                        r = run_code(work, code, step, a)
                        stage = "harness"
                        m["python_runs"] += 1
                        m["python_errors"] += int(r["returncode"] != 0)
                        m["python_timeouts"] += int(r["timed_out"])
                        result = r["output"]
                        log.write(json.dumps(dict(turn=m["turns"], run=r), ensure_ascii=False) + "\n")
                else:
                    m["bad_tool_calls"] += 1
                    result = f"没有名为 {fn} 的工具。"
                left = a.max_turns - m["turns"]
                note = f"\n\n[还剩 {left} 轮]" if left > 3 else (
                    REMIND[proto].format(left=left) if left > 0 else "\n\n[轮数已用完]")
                messages.append(dict(role="tool", tool_call_id=c.get("id"), content=result + ("" if fn == "submit" else note)))
            snapshot()
            if m["submitted"]:
                m["stop_reason"] = "submitted"
                break
        m["stop_reason"] = m["stop_reason"] or "max_turns"
    except Exception as e:
        m["stop_reason"] = "error"
        m["error"] = repr(e)
        # api：模型接口调用失败；api_response：接口返回的内容不成形；exec_infra：代码执行环境（srun、容器）失败；
        # harness：运行框架自身在处理模型输出时出错。前三种是接口或基础设施故障；最后一种不是，不能自动排除。
        m["error_kind"] = locals().get("stage", "harness")
        if proto == 2 and m["turns"] > (snaps[-1]["turn"] if snaps else 0):      # 这一轮中途出错：补记这一轮的答案状态，保证每个已开始的轮次都有记录
            try:
                snapshot()
            except Exception as e2:
                m["snapshot_error"] = repr(e2)
    log.close()
    m["wall_seconds"] = round(time.time() - t0, 1)
    m["answer_file_exists"] = (work / "answer.json").exists()
    if proto == 2:
        m["snapshots"] = snaps
        m["nonzero_returncodes"] = m["python_errors"]      # 文档 13：这个数是"非零返回码次数"，不等于模型出错的次数
        m["uncached_prompt_tokens"] = m["prompt_tokens"] - m["cached_tokens"]
    (out / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{m['label']} {m['task']} rep{m['rep']}: {m['stop_reason']}，{m['turns']} 轮，运行代码 {m['python_runs']} 次"
          f"（报错 {m['python_errors']}），输入 {m['prompt_tokens']} 输出 {m['completion_tokens']} token，{m['wall_seconds']} 秒 -> {out}")
    return m


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="导出的题目目录，例如 sandbox/T01")
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", help="记录用的名称，默认同 model")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--key-env", required=True, help="存放 API 密钥的环境变量名")
    ap.add_argument("--extra", help='附加到请求体的 JSON，例如 \'{"thinking": {"type": "enabled"}}\'')
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--isolation", choices=["singularity", "slurm", "none"], default="singularity")
    ap.add_argument("--srun-args", default="", help="isolation=slurm 时附加给 srun 的参数。在 salloc 取得的分配里运行时可以留空")
    ap.add_argument("--rootfs", default=f"/tmp/{os.environ.get('USER', 'user')}-rootfs")
    ap.add_argument("--env-prefix", default=sys.prefix)
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--max-tokens", type=int, default=1_500_000, help="单次运行输入加输出的 token 上限")
    ap.add_argument("--exec-timeout", type=int, default=600)
    ap.add_argument("--api-timeout", type=int, default=900)
    ap.add_argument("--protocol", type=int, choices=[1, 2], default=1,
                    help="1：直流 12 题和 AC01 用的原协议；2：新交流题组（可声明没有找到合规方案，每轮保存答案快照）")
    return ap


if __name__ == "__main__":
    run(parser().parse_args())
