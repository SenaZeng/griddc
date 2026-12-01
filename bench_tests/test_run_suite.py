"""正式运行的清单和驱动（scripts/ac_run_suite.py）。不调用模型：运行框架用替身。"""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("runsuite", Path(__file__).resolve().parents[1] / "scripts" / "ac_run_suite.py")
RS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RS)


def test_plan_counts_match_doc13():
    items = RS.build_plan(range(1, 9), range(1, 9))
    main, supp = [x for x in items if x["tier"] == "main"], [x for x in items if x["tier"] == "supp"]
    assert len(items) == 48 and len(main) == 40 and len(supp) == 8 and 3 * len(items) == 144          # 文档 13 第 9 节：每个模型 48 次，共 144 次，主档 120 次
    assert sum(1 for x in main if x["public"]) == 24 and sum(1 for x in main if not x["public"]) == 16
    assert all(x["rep"] <= 2 for x in main if not x["public"]) and max(x["rep"] for x in main if x["public"]) == 3
    assert items.index(supp[0]) > items.index(main[-1])                                                # 先主档，后补充档
    assert sorted({x["task"] for x in supp}) == ["AC11", "AC13", "AC14", "AC16"]


def test_supplementary_selection_and_substitutes():
    assert RS.supp_numbers({1, 2, 3, 4, 5, 6, 7, 8}) == [1, 3, 4, 6]
    assert RS.supp_numbers({1, 2, 4, 5, 6, 7}) == [1, 4, 6, 2]            # 无功主导空缺：用电压主导替补
    assert RS.supp_numbers({1, 2, 5, 7, 8}) == [1, 2, 7, 5]               # 三道空缺：依次用电压主导、对照、负荷水平 0.85
    assert RS.supp_numbers({1, 8}) == [1]                                 # 低参考容量题不在补充档的名单里
    items = RS.build_plan([1, 2, 5, 8], [1, 5])                           # 有空缺时次数相应减少，不补
    assert sum(1 for x in items if x["tier"] == "main") == 4 * 3 + 2 * 2 and sum(1 for x in items if x["tier"] == "supp") == 3 * 2


def meta(item, label="m1", **over):
    """一份完整的结束记录，字段与运行框架写下的一致。"""
    t = RS.TIERS[item["tier"]]
    m = dict(task=item["task"], label=label, rep=item["rep"], model=label, protocol=2, max_turns=t["max_turns"], max_tokens=t["max_tokens"],
             turns=3, started="2026-12-01 10:00:00", wall_seconds=12.5, stop_reason="submitted")
    m.update(over)
    return m


def _finish(out, item, **over):
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps(meta(item, **over)))


def _setup(tmp_path, monkeypatch, extra=None, holdout=(), gate=True):
    root = tmp_path / "repo"
    (root / "bench_out_ac").mkdir(parents=True)
    monkeypatch.setattr(RS, "ROOT", root)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(tmp_path / "private"))
    monkeypatch.setenv("FAKE_KEY", "x")
    if gate:
        monkeypatch.setattr(RS, "startup_gate", lambda a: [])              # 启动检查另有专门的测试
    (root / "bench_out_ac" / "models_ac2.json").write_text(json.dumps([dict(label="m1", model="m1", base_url="u", extra=extra, key_env="FAKE_KEY")]))
    (root / "bench_out_ac" / "run_plan.json").write_text(json.dumps(dict(models=["m1"], per_model=RS.build_plan([1], list(holdout)))))
    return root, SimpleNamespace(label="m1", tier="all", srun_args="", dry_run=False)


ITEM = dict(tier="main", task="AC11", public=True, rep=1)


def test_driver_skips_reruns_infra_once_and_keeps_holdout_private(tmp_path, monkeypatch, capsys):
    root, a = _setup(tmp_path, monkeypatch, holdout=[1])
    priv, calls = tmp_path / "private", []

    def fake_launch(cfg, item, sandbox, out, a):
        calls.append((item["tier"], item["task"], item["rep"], str(sandbox)))
        n = sum(1 for c in calls if c[:3] == (item["tier"], item["task"], item["rep"]))
        infra = item["task"] == "AC11" and item["tier"] == "main" and ((item["rep"] == 2 and n == 1) or item["rep"] == 3)     # rep2 第一次故障；rep3 每次都故障
        _finish(out, item, **(dict(stop_reason="error", error_kind="api") if infra else {}))
        return 0
    monkeypatch.setattr(RS, "launch", fake_launch)
    RS.cmd_run(a)
    out = capsys.readouterr().out
    main_pub = root / "runs_ac2" / "main" / "m1" / "AC11"
    assert RS.state(main_pub / "rep1") == "done" and RS.state(main_pub / "rep2") == "done" and (main_pub / "rep2__infra1" / "meta.json").is_file()     # 故障的记录留存，重跑一次成功
    assert RS.state(main_pub / "rep3") == "infra" and (main_pub / "rep3__infra1").is_dir()                 # 重跑仍故障：两份都留着
    assert (priv / "runs_ac2" / "main" / "m1" / "AC51" / "rep2" / "meta.json").is_file() and not list(root.rglob("AC51*"))      # 保留题的记录在不公开目录
    assert any(c[1] == "AC51" and c[3].startswith(str(priv)) for c in calls)
    assert "因故障重跑 2" in out and "故障后保留现状 1" in out and not (root / "runs_ac2" / ".lock_m1").exists()
    n = len(calls)
    RS.cmd_run(a)                                                          # 再启动：完整的记录全部跳过，重跑过仍故障的不再重跑
    assert len(calls) == n


def test_runner_exits_before_creating_the_record_directory(tmp_path, monkeypatch, capsys):
    """运行框架一启动就退出、连记录目录都没建：模型没有被调用过。不算完成，立即停下；查明原因后重新启动照常运行。"""
    root, a = _setup(tmp_path, monkeypatch)
    ok, launched = [], []

    def fake_launch(cfg, item, sandbox, out, a):
        launched.append((item["tier"], item["rep"]))
        if item["rep"] == 2 and item["tier"] == "main" and not ok:
            return 1
        _finish(out, item)
        return 0
    monkeypatch.setattr(RS, "launch", fake_launch)
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    out = capsys.readouterr().out
    assert "模型没有被调用过" in out and "本次完成 1" in out and "已停止" in out and launched == [("main", 1), ("main", 2)]
    assert not (root / "runs_ac2" / ".lock_m1").exists()
    ok.append(1)
    RS.cmd_run(a)
    assert "本次完成 4，已有记录跳过 1" in capsys.readouterr().out


def test_directory_without_any_model_trace_is_still_not_rerun(tmp_path, monkeypatch, capsys):
    """评审的反例：记录目录建了，里面没有对话记录、代码、答案、快照。这不能证明模型没有被调用过
    （运行框架先建目录再调用接口，对话记录有缓冲），所以不能自动重新启动，更不能不占名额地重跑。"""
    root, a = _setup(tmp_path, monkeypatch)
    target = root / "runs_ac2" / "main" / "m1" / "AC11" / "rep1"
    (target / "work").mkdir(parents=True)
    (target / "work" / "prompt.md").write_text("题面")
    (target / "transcript.jsonl").write_text("")
    assert RS.state(target, ITEM, "m1") == "incomplete"
    calls = []
    monkeypatch.setattr(RS, "launch", lambda cfg, item, sandbox, out, a: (calls.append((item["tier"], item["rep"])), _finish(out, item), 0)[2])
    for _ in range(2):
        with pytest.raises(SystemExit):
            RS.cmd_run(a)
    assert ("main", 1) not in calls and (target / "work" / "prompt.md").read_text() == "题面" and not list(target.parent.glob("rep1__*"))
    assert "记录不完整待核查 1" in capsys.readouterr().out


def test_incomplete_meta_is_not_done(tmp_path, monkeypatch, capsys):
    """评审实际复现的反例：运行框架返回码为 1，meta.json 的内容是 {}，原先被计为完成。"""
    root, a = _setup(tmp_path, monkeypatch)
    target = root / "runs_ac2" / "main" / "m1" / "AC11" / "rep1"

    def fake_launch(cfg, item, sandbox, out, a):
        out.mkdir(parents=True)
        (out / "meta.json").write_text("{}")
        RS.exit_file(out).write_text(json.dumps(dict(returncode=1)))
        return 1
    monkeypatch.setattr(RS, "launch", fake_launch)
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    out = capsys.readouterr().out
    assert "本次完成 0" in out and "已停止" in out and RS.state(target, ITEM, "m1") == "incomplete" and (target / "meta.json").read_text() == "{}"
    # 其他几种不完整：读不出来；字段齐全但返回码不是 0；字段齐全但属于别的题、别的模型或别的预算；结束方式不是运行框架会写的
    cases = [("{", None), (json.dumps(meta(ITEM)), 1), (json.dumps(meta(ITEM, task="AC13")), 0), (json.dumps(meta(ITEM, label="m2")), 0),
             (json.dumps(meta(ITEM, max_turns=60)), 0), (json.dumps(meta(ITEM, stop_reason="submit")), 0), (json.dumps(meta(ITEM, stop_reason="error")), 0),
             (json.dumps([1, 2]), 0)]
    for text, rc in cases:
        (target / "meta.json").write_text(text)
        RS.exit_file(target).unlink(missing_ok=True)
        if rc is not None:
            RS.exit_file(target).write_text(json.dumps(dict(returncode=rc)))
        assert RS.state(target, ITEM, "m1") == "incomplete", text
    (target / "meta.json").write_text(json.dumps(meta(ITEM)))                   # 完整的记录、返回码 0：完成
    RS.exit_file(target).write_text(json.dumps(dict(returncode=0)))
    assert RS.state(target, ITEM, "m1") == "done"
    (target / "meta.json").write_text(json.dumps(meta(ITEM, stop_reason="error", error_kind="harness")))   # 运行框架自身出错：是有效运行，不是基础设施故障
    assert RS.state(target, ITEM, "m1") == "done"


def test_interrupted_run_is_kept_and_rerun_only_after_resolve(tmp_path, monkeypatch, capsys):
    """模型已经应答过若干轮，进程被杀，没有 meta.json。再启动多少次都不能删记录、不能自动重跑；
    人工登记为基础设施故障之后重跑一次；第二次再中断就不再有名额。"""
    root, a = _setup(tmp_path, monkeypatch)
    target = root / "runs_ac2" / "main" / "m1" / "AC11" / "rep1"
    crash, calls = [True], []

    def fake_launch(cfg, item, sandbox, out, a):
        calls.append((item["tier"], item["rep"]))
        if item["tier"] == "main" and item["rep"] == 1 and crash[0]:
            (out / "work").mkdir(parents=True)
            (out / "work" / "step_01.py").write_text("print(1)")
            (out / "transcript.jsonl").write_text('{"turn": 1}\n')
            RS.exit_file(out).write_text(json.dumps(dict(returncode=-9)))
            return -9
        _finish(out, item)
        return 0
    monkeypatch.setattr(RS, "launch", fake_launch)
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    assert calls == [("main", 1)] and "已停止" in capsys.readouterr().out
    for _ in range(3):
        with pytest.raises(SystemExit):
            RS.cmd_run(a)
    assert calls.count(("main", 1)) == 1 and (target / "work" / "step_01.py").read_text() == "print(1)"
    assert "记录不完整待核查 1" in capsys.readouterr().out
    with pytest.raises(SystemExit):                                         # 理由太短不接受
        RS.cmd_resolve(SimpleNamespace(label="m1", tier="main", task="AC11", rep=1, reason="断了"))
    RS.cmd_resolve(SimpleNamespace(label="m1", tier="main", task="AC11", rep=1, reason="登录节点会话 12:30 断开，作业记录为证"))
    kept = target.with_name("rep1__infra1")
    assert (kept / "work" / "step_01.py").is_file() and json.loads((kept / "resolution.json").read_text())["decided"] == "infrastructure_failure"
    assert json.loads((kept / "driver_exit.json").read_text())["returncode"] == -9 and not RS.exit_file(target).exists()
    with pytest.raises(SystemExit):                                         # 重跑一次，又中断
        RS.cmd_run(a)
    assert calls.count(("main", 1)) == 2
    with pytest.raises(SystemExit):                                         # 名额已用完，不能再登记
        RS.cmd_resolve(SimpleNamespace(label="m1", tier="main", task="AC11", rep=1, reason="登录节点会话又断开了一次，作业记录为证"))
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    assert calls.count(("main", 1)) == 2 and (target / "work" / "step_01.py").is_file()


def test_run_is_blocked_before_any_model_call_when_startup_check_fails(tmp_path, monkeypatch, capsys):
    """评审的反例：只有一个模型、一项清单，没有冻结记录、没有 git 验收、没有隔离验收记录，原先的驱动照样调用运行框架。"""
    root, a = _setup(tmp_path, monkeypatch, gate=False)                     # 用真的启动检查
    calls = []
    monkeypatch.setattr(RS, "launch", lambda *x, **k: calls.append(1) or 0)
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    out = capsys.readouterr().out
    assert calls == [] and "启动检查没有通过，不调用模型" in out and "一 隔离" in out and "二 仓库" in out
    assert not (root / "runs_ac2" / ".lock_m1").exists()                    # 连运行锁都没有取
    a.dry_run = True                                                        # 空跑：列出问题和会做什么，但以非零状态结束
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    out = capsys.readouterr().out
    assert calls == [] and "空跑" in out and "将运行" in out


def test_launch_arguments_and_holdout_log(tmp_path, monkeypatch):
    root, a = _setup(tmp_path, monkeypatch, extra=dict(enable_thinking=True))
    a.srun_args = "--jobid=123 -w cpu01"
    seen = {}

    def fake_run(cmd, cwd=None, stdout=None, stderr=None):
        seen["cmd"], seen["stdout"] = cmd, stdout
        if stdout is not None:
            stdout.write("something\n")
        Path(cmd[cmd.index("--out") + 1]).mkdir(parents=True, exist_ok=True)
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(RS.subprocess, "run", fake_run)
    cfg = json.loads((root / "bench_out_ac" / "models_ac2.json").read_text())[0]
    RS.launch(cfg, dict(tier="main", task="AC11", public=True, rep=1), root / "sb", root / "o", a)
    assert json.loads(seen["cmd"][seen["cmd"].index("--extra") + 1]) == dict(enable_thinking=True) and seen["stdout"] is None
    assert "--srun-args=--jobid=123 -w cpu01" in seen["cmd"] and "--srun-args" not in seen["cmd"]      # 一个参数，不是分开的两个
    from gdbench import runner
    assert runner.parser().parse_args(seen["cmd"][3:]).srun_args == "--jobid=123 -w cpu01"             # 下层的命令行解析能照原样读出来
    assert json.loads(RS.exit_file(root / "o").read_text())["returncode"] == 0                          # 返回码记在记录目录旁边
    RS.launch(cfg, dict(tier="main", task="AC51", public=False, rep=1), root / "sb", root / "o2", a)
    log = tmp_path / "private" / "logs" / "run_m1_main_AC51_rep1.log"
    assert "something" in log.read_text(encoding="utf-8") and str(root) not in str(log)


def test_scorer_uses_the_same_completeness_rule(tmp_path):
    """判分程序与运行驱动对"完整的结束记录"用同一个判据：不完整的不判分、不计入有效运行。"""
    from gdbench import score_runs_ac2 as SC
    assert SC.META_KEYS == RS.META_KEYS and SC.STOP_REASONS == RS.STOP_REASONS and SC.INFRA == RS.INFRA
    d = tmp_path / "m1" / "AC11" / "rep1"
    d.mkdir(parents=True)
    for text, rc, ok in (("{}", None, False), (json.dumps(meta(ITEM)), None, True), (json.dumps(meta(ITEM)), 1, False), (json.dumps(meta(ITEM)), 0, True),
                         (json.dumps(meta(ITEM, stop_reason="submit")), 0, False), ("{", 0, False)):
        (d / "meta.json").write_text(text)
        RS.exit_file(d).unlink(missing_ok=True)
        if rc is not None:
            RS.exit_file(d).write_text(json.dumps(dict(returncode=rc)))
        assert (SC.record_problem(d)[0] is None) is ok and (RS.meta_problem(d) is None) is ok, text
