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


def test_task_and_holdout_checks(tmp_path, monkeypatch):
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
    hk = make(priv, "AC51", False)
    S.write_sandbox(priv / "tasks" / "AC51", priv / "sandbox" / "AC51")
    priv.chmod(0o700)
    for f in ("master_seed", "commit_salt"):
        (priv / f).write_text("x" * 64)
        (priv / f).chmod(0o600)
    c = S.commitment({"AC11": key["hashes"]}, [dict(task_id="AC51", files=hk["hashes"], reference_sha256="r")], "x" * 64)
    (root / "bench_out_ac" / "suite_commitment.json").write_text(json.dumps(c), encoding="utf-8")
    assert PC.check_tasks() == [] and PC.check_holdout() == []
    assert PC.check_keys(["NO_SUCH_VAR_123"]) == ["环境变量 NO_SUCH_VAR_123 没有设置"]

    (root / "sandbox_ac" / "AC11" / "task_ac.json").write_text("{}")               # 隔离副本里多了一个文件
    assert any("恰好" in b for b in PC.check_tasks())
    (root / "sandbox_ac" / "AC11" / "task_ac.json").unlink()
    p = root / "sandbox_ac" / "AC11" / "prompt.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n参考 200.0 MW\n", encoding="utf-8")   # 题面里出现了参考容量
    bad = PC.check_tasks()
    assert any("参考容量" in b for b in bad) and any("与题目目录里的不同" in b for b in bad)

    priv.chmod(0o755)
    (priv / "master_seed").chmod(0o644)
    bad = PC.check_holdout()
    assert any("700" in b for b in bad) and any("master_seed" in b for b in bad)
    priv.chmod(0o700)
    (priv / "keys" / "AC51.json").unlink()
    assert any("1 道" in b and "0 道" in b for b in PC.check_holdout())
    monkeypatch.setenv("GRIDDC_PRIVATE", str(root / "inside"))
    assert PC.check_holdout() == ["不公开目录在仓库里面"]
