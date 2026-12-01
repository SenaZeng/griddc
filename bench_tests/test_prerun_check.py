"""正式运行前的启动检查（scripts/ac_prerun_check.py）：探测结果的判断，以及题目和保留题两项检查。隔离探测本身要在集群上跑。"""
import importlib.util
import json
from pathlib import Path

from gdbench import ac_suite as S
from gdbench import audit_cases as C

spec = importlib.util.spec_from_file_location("prerun", Path(__file__).resolve().parents[1] / "scripts" / "ac_prerun_check.py")
PC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PC)


def test_probe_judgement():
    clean = dict(paths={"/home/u": dict(exists=False), "/repo/keys": dict(exists=False, error="FileNotFoundError")}, env=[], home="/home/u",
                 cwd_files=["step_01.py"], net={"1.1.1.1": "OSError", "api.deepseek.com": "gaierror"}, write={"/usr": "OSError", "/home/u": "FileNotFoundError"})
    assert PC.judge_probe(clean) == []                                             # HOME 变量有值但目录不存在：不算问题
    leaky = json.loads(json.dumps(clean))
    leaky["paths"]["/repo/keys"] = dict(exists=True, listing=8)
    leaky["env"] = ["DEEPSEEK_API_KEY"]
    leaky["net"]["1.1.1.1"] = "connected"
    leaky["write"]["/usr"] = "writable"
    leaky["cwd_files"] = ["answer.json", "step_01.py"]
    bad = PC.judge_probe(leaky)
    assert len(bad) == 5 and any("/repo/keys" in b for b in bad) and any("外网" in b for b in bad) and any("环境变量" in b for b in bad)


def build(tmp_path, monkeypatch, models=3):
    """一个最小的"已冻结"现场：一道公开题、一道保留题、冻结记录、模型配置、运行清单，全部提交进一个临时 git 仓库。"""
    import subprocess
    root, priv = tmp_path / "repo", tmp_path / "private"
    monkeypatch.setattr(PC, "ROOT", root)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(priv))

    def make(base, tid, public):
        tdir = base / "tasks" / tid
        C.two_bus(tdir, 0.01, 0.10)
        t = json.loads((tdir / "task_ac.json").read_text(encoding="utf-8"))
        t["task_id"] = tid
        (tdir / "task_ac.json").write_text(json.dumps(t), encoding="utf-8")
        S.write_prompt(tdir, "（说明）")
        plan = dict(dc_mw=200.0, p_mw={}, vm_pu={"ext_grid_0": 1.05})
        return S.write_key(base / "keys" / f"{tid}.json", tdir, dict(dc_mw=200.0, plan=plan, method="h", start="h"), category="测试", public=public)
    key = make(root / "bench_out_ac", "AC11", True)
    S.write_sandbox(root / "bench_out_ac" / "tasks" / "AC11", root / "sandbox_ac" / "AC11")
    make(priv, "AC51", False)
    S.write_sandbox(priv / "tasks" / "AC51", priv / "sandbox" / "AC51")
    priv.chmod(0o700)
    for name in ("master_seed", "commit_salt"):
        (priv / name).write_text("x" * 64)
        (priv / name).chmod(0o600)
    out = root / "bench_out_ac"
    (out / "suite_public.json").write_text(json.dumps([dict(task_id="AC11", number=1, files=key["hashes"])]), encoding="utf-8")
    (out / "suite_commitment.json").write_text(json.dumps(PC.BS.compute_commitment(priv, "x" * 64, root)[0]), encoding="utf-8")
    ms = [dict(label=f"m{k}", model=f"m{k}", base_url="u", extra=None, key_env=f"FAKE_KEY_{k}") for k in range(models)]
    (out / "models_ac2.json").write_text(json.dumps(ms), encoding="utf-8")
    items = PC.RS.build_plan([1], [1])
    (out / "run_plan.json").write_text(json.dumps(dict(tiers=PC.RS.TIERS, exec_timeout=PC.RS.EXEC_TIMEOUT, public=["AC11"], holdout=["AC51"],
                                                        supplementary=["AC11"], per_model=items, models=[m["label"] for m in ms])), encoding="utf-8")
    for m in ms:                                                            # AC01 试验时冻结下来的调用参数（模型配置必须与之一致）
        d = root / "runs_ac" / m["label"] / "AC01" / "rep1"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps(dict(label=m["label"], model=m["model"], base_url=m["base_url"], extra=m["extra"])), encoding="utf-8")
    (root / ".gitignore").write_text("bench_out_ac/keys/\nsandbox_ac/\nruns_ac/\nruns_ac2/\n")
    for cmd in (["git", "init", "-q"], ["git", "add", "."], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "freeze"]):
        subprocess.run(cmd, cwd=root, check=True, capture_output=True)
    for k in range(models):
        monkeypatch.setenv(f"FAKE_KEY_{k}", "x")
    return root, priv


def everything():
    return PC.check_repo() + PC.check_tasks() + PC.check_holdout() + PC.check_keys() + PC.check_plan()


def no_numbers(msgs):
    """保留题的报错里不能出现参考容量之类的数值。"""
    return not any("200" in m for m in msgs)


def test_clean_frozen_suite_passes(tmp_path, monkeypatch):
    build(tmp_path, monkeypatch)
    assert everything() == []


def test_public_task_checks(tmp_path, monkeypatch):
    root, _ = build(tmp_path, monkeypatch)
    (root / "sandbox_ac" / "AC11" / "task_ac.json").write_text("{}")               # 隔离副本里多了一个文件
    assert any("恰好" in b for b in PC.check_tasks())
    (root / "sandbox_ac" / "AC11" / "task_ac.json").unlink()
    p = root / "sandbox_ac" / "AC11" / "prompt.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n参考 200.0 MW\n", encoding="utf-8")   # 题面里出现了参考容量
    bad = PC.check_tasks()
    assert any("参考容量" in b for b in bad) and any("与题目目录里的不同" in b for b in bad)


def test_holdout_sandbox_modified_is_caught(tmp_path, monkeypatch):
    """评审的反例：交给模型的保留题文件与冻结的题目不是同一份。"""
    _, priv = build(tmp_path, monkeypatch)
    f = priv / "sandbox" / "AC51" / "network.json"
    f.write_bytes(f.read_bytes() + b" ")
    bad = PC.check_holdout()
    assert any("AC51" in b and "network.json" in b and "不同" in b for b in bad) and no_numbers(bad)
    f.unlink()
    f.symlink_to(priv / "tasks" / "AC51" / "network.json")                          # 内容相同，但是个链接
    bad = PC.check_holdout()
    assert any("不是普通文件" in b for b in bad) and no_numbers(bad)


def test_holdout_changed_after_commitment_is_caught(tmp_path, monkeypatch):
    """评审的反例：冻结记录提交之后，保留题的参考方案被换掉。道数没变、key 自己也自洽，只有复算冻结记录才看得出。"""
    _, priv = build(tmp_path, monkeypatch)
    kf = priv / "keys" / "AC51.json"
    key = json.loads(kf.read_text(encoding="utf-8"))
    key["reference_frozen"]["dc_mw"] = 150.0
    key["reference_frozen"]["plan"]["dc_mw"] = 150.0
    kf.write_text(json.dumps(key), encoding="utf-8")
    assert PC.check_holdout() == []                                                # 旧的检查看不出来
    bad = PC.check_repo()
    assert len(bad) == 1 and "保留题" in bad[0] and "冻结记录" in bad[0] and no_numbers(bad) and "150" not in bad[0]


def test_public_reference_or_threshold_changed_is_caught(tmp_path, monkeypatch):
    root, _ = build(tmp_path, monkeypatch)
    kf = root / "bench_out_ac" / "keys" / "AC11.json"
    key = json.loads(kf.read_text(encoding="utf-8"))
    key["pass_ratio"] = 0.5                                                         # 通过门槛被改低
    kf.write_text(json.dumps(key), encoding="utf-8")
    bad = PC.check_repo()
    assert len(bad) == 1 and "公开题的冻结参考方案、通过门槛" in bad[0]
    key["pass_ratio"] = S.PASS_RATIO
    key["band"] = dict(anything=1)                                                  # 补充分析往 key 里加并列报告的内容：不影响冻结记录
    key["reference_best_known"] = dict(dc_mw=201.0, plan={})
    kf.write_text(json.dumps(key), encoding="utf-8")
    assert PC.check_repo() == []


def test_commitment_file_edited_or_uncommitted(tmp_path, monkeypatch):
    root, _ = build(tmp_path, monkeypatch)
    cf = root / "bench_out_ac" / "suite_commitment.json"
    c = json.loads(cf.read_text(encoding="utf-8"))
    c["holdout_commitment"] = "0" * 64
    cf.write_text(json.dumps(c), encoding="utf-8")
    bad = PC.check_repo()
    assert any("未提交的改动" in b for b in bad) and any("重新算出的冻结记录与已提交的不同" in b for b in bad)


def test_key_check_cannot_pass_with_nothing_to_check(tmp_path, monkeypatch):
    root, _ = build(tmp_path, monkeypatch)
    assert PC.check_keys() == []
    monkeypatch.delenv("FAKE_KEY_1")
    assert PC.check_keys() == ["环境变量 FAKE_KEY_1 没有设置"]
    ms = json.loads((root / "bench_out_ac" / "models_ac2.json").read_text())
    for m in ms:
        m["key_env"] = ""
    (root / "bench_out_ac" / "models_ac2.json").write_text(json.dumps(ms))
    assert len(PC.check_keys()) == 1 and "没有任何要检查的" in PC.check_keys()[0]     # 评审的反例：空名单不能算通过
    assert any("key_env 没有填" in b for b in PC.check_plan())


def test_run_plan_must_match_frozen_suite(tmp_path, monkeypatch):
    root, priv = build(tmp_path, monkeypatch)
    pf = root / "bench_out_ac" / "run_plan.json"
    plan = json.loads(pf.read_text())
    edited = json.loads(json.dumps(plan))
    edited["per_model"].append(dict(tier="main", task="AC11", public=True, rep=4))  # 多跑一次
    pf.write_text(json.dumps(edited))
    bad = PC.check_plan()
    assert any("重新生成的不一致" in b for b in bad) and any("未提交的改动" in b for b in PC.check_repo())
    edited = json.loads(json.dumps(plan))
    edited["per_model"].append(edited["per_model"][0])                              # 重复的组合
    pf.write_text(json.dumps(edited))
    assert any("重复的组合" in b for b in PC.check_plan())
    edited = json.loads(json.dumps(plan))
    edited["tiers"]["main"]["max_turns"] = 60                                       # 预算被改
    pf.write_text(json.dumps(edited))
    assert any("轮数" in b for b in PC.check_plan())
    pf.write_text(json.dumps(plan))
    assert PC.check_plan() == []
    (priv / "keys" / "AC51.json").rename(priv / "keys" / "AC57.json")               # 保留题换了一道：清单对不上
    assert any("不一致" in b for b in PC.check_plan())


def test_wrong_number_of_models(tmp_path, monkeypatch):
    build(tmp_path, monkeypatch, models=2)
    assert any("登记的是 3 个" in b for b in PC.check_plan())


def test_private_dir_rules(tmp_path, monkeypatch):
    root, priv = build(tmp_path, monkeypatch)
    priv.chmod(0o755)
    (priv / "master_seed").chmod(0o644)
    bad = PC.check_holdout()
    assert any("700" in b for b in bad) and any("master_seed" in b for b in bad)
    priv.chmod(0o700)
    (priv / "keys" / "AC51.json").unlink()
    assert any("1 道" in b and "0 道" in b for b in PC.check_holdout())
    monkeypatch.setenv("GRIDDC_PRIVATE", str(root / "inside"))
    assert PC.check_holdout() == ["不公开目录在仓库里面"]


def test_models_must_be_the_frozen_ac01_models(tmp_path, monkeypatch):
    """评审：只查"是 3 个模型"不够，调用参数必须就是 AC01 试验时冻结的那三个。"""
    root, _ = build(tmp_path, monkeypatch)
    assert PC.check_plan() == []
    mf = root / "bench_out_ac" / "models_ac2.json"
    ms = json.loads(mf.read_text())
    ms[1]["model"] = "another-model"                                        # 换了一个模型名
    mf.write_text(json.dumps(ms))
    assert any("m1" in b and "AC01 运行记录" in b for b in PC.check_plan())
    ms[1]["model"], ms[1]["extra"] = "m1", dict(enable_thinking=True)       # 附加参数变了
    mf.write_text(json.dumps(ms))
    assert any("m1" in b and "AC01 运行记录" in b for b in PC.check_plan())
    import shutil
    shutil.rmtree(root / "runs_ac")                                         # 没有 AC01 的记录可对照：不能算通过
    assert any("找不到 AC01 的运行记录" in b for b in PC.check_plan())


def test_acceptance_record_binds_commit_allocation_and_srun_args(tmp_path, monkeypatch):
    """运行驱动放行所依据的隔离验收记录：必须是在同一个提交、同一个计算分配、同样的 srun 参数下，一次完整通过的启动检查。"""
    root, _ = build(tmp_path, monkeypatch)
    monkeypatch.setenv("SLURM_JOB_ID", "111")
    assert PC.static_problems() == []
    assert any("还没有隔离验收记录" in b for b in PC.acceptance_problems(""))
    rec = PC.acceptance_summary("-w cpu01", True)
    PC.acceptance_file().parent.mkdir(parents=True, exist_ok=True)
    PC.acceptance_file().write_text(json.dumps(rec, ensure_ascii=False))
    assert PC.acceptance_problems("-w cpu01") == []
    assert any("srun 参数" in b for b in PC.acceptance_problems(""))                       # 正式运行的 srun 参数与验收时不同
    monkeypatch.setenv("SLURM_JOB_ID", "222")                                               # 换了一个计算分配：那一份记录不适用
    assert any("还没有隔离验收记录" in b for b in PC.acceptance_problems("-w cpu01"))
    monkeypatch.setenv("SLURM_JOB_ID", "111")
    PC.acceptance_file().write_text(json.dumps(dict(rec, isolation_checked=False), ensure_ascii=False))    # 跳过隔离检查的结果不能放行
    assert any("不是一次完整通过" in b for b in PC.acceptance_problems("-w cpu01"))
    PC.acceptance_file().write_text(json.dumps(rec, ensure_ascii=False))
    import subprocess
    (root / "README").write_text("x")                                                       # 验收之后又有新的提交
    for cmd in (["git", "add", "README"], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "later"]):
        subprocess.run(cmd, cwd=root, check=True, capture_output=True)
    assert any("提交号" in b for b in PC.acceptance_problems("-w cpu01"))
    assert "200" not in json.dumps(rec, ensure_ascii=False)                                 # 验收摘要里没有参考容量



def test_run_driver_gate_passes_on_a_frozen_and_accepted_suite(tmp_path, monkeypatch):
    """正面的情形：冻结、提交、验收都齐了，运行驱动的启动检查放行；之后任何一处被改，立即不放行。"""
    root, priv = build(tmp_path, monkeypatch)
    monkeypatch.setenv("SLURM_JOB_ID", "111")
    PC.acceptance_file().parent.mkdir(parents=True, exist_ok=True)
    PC.acceptance_file().write_text(json.dumps(PC.acceptance_summary("", True), ensure_ascii=False))
    from types import SimpleNamespace
    monkeypatch.setattr(PC.RS, "ROOT", root)
    a = SimpleNamespace(label="m0", tier="all", srun_args="", dry_run=False)
    assert PC.RS.startup_gate(a) == []
    kf = priv / "keys" / "AC51.json"                                        # 验收之后保留题的参考方案被换掉
    key = json.loads(kf.read_text(encoding="utf-8"))
    key["reference_frozen"]["dc_mw"] = 150.0
    key["reference_frozen"]["plan"]["dc_mw"] = 150.0
    kf.write_text(json.dumps(key), encoding="utf-8")
    bad = PC.RS.startup_gate(a)
    assert len(bad) == 1 and "二 仓库" in bad[0] and "保留题" in bad[0] and "150" not in bad[0]
