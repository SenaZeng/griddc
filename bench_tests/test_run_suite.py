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


def test_driver_skips_reruns_infra_once_and_keeps_holdout_private(tmp_path, monkeypatch, capsys):
    root, priv = tmp_path / "repo", tmp_path / "private"
    (root / "bench_out_ac").mkdir(parents=True)
    monkeypatch.setattr(RS, "ROOT", root)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(priv))
    monkeypatch.setenv("FAKE_KEY", "x")
    (root / "bench_out_ac" / "models_ac2.json").write_text(json.dumps([dict(label="m1", model="m1", base_url="u", extra=None, key_env="FAKE_KEY")]))
    plan = dict(models=["m1"], per_model=RS.build_plan([1], [1]))
    (root / "bench_out_ac" / "run_plan.json").write_text(json.dumps(plan))
    calls = []

    def fake_launch(cfg, item, sandbox, out, a):
        calls.append((item["tier"], item["task"], item["rep"], str(sandbox)))
        out.mkdir(parents=True, exist_ok=True)
        n = sum(1 for c in calls if c[:3] == (item["tier"], item["task"], item["rep"]))
        infra = item["task"] == "AC11" and item["tier"] == "main" and ((item["rep"] == 2 and n == 1) or item["rep"] == 3)     # rep2 第一次故障；rep3 每次都故障
        (out / "meta.json").write_text(json.dumps(dict(stop_reason="error", error_kind="api") if infra else dict(stop_reason="submit")))
        return 0
    monkeypatch.setattr(RS, "launch", fake_launch)
    a = SimpleNamespace(label="m1", tier="all", srun_args="", dry_run=False)
    RS.cmd_run(a)
    out = capsys.readouterr().out
    main_pub = root / "runs_ac2" / "main" / "m1" / "AC11"
    assert RS.state(main_pub / "rep1") == "done" and RS.state(main_pub / "rep2") == "done" and (main_pub / "rep2__infra1" / "meta.json").is_file()     # 故障的记录留存，重跑一次成功
    assert RS.state(main_pub / "rep3") == "infra" and (main_pub / "rep3__infra1").is_dir()                 # 重跑仍故障：两份都留着
    assert (priv / "runs_ac2" / "main" / "m1" / "AC51" / "rep2" / "meta.json").is_file() and not list(root.rglob("AC51*"))      # 保留题的记录在不公开目录
    assert any(c[1] == "AC51" and c[3].startswith(str(priv)) for c in calls)
    assert "因故障重跑 2" in out and "故障后保留现状 1" in out and not (root / "runs_ac2" / ".lock_m1").exists()
    n = len(calls)
    RS.cmd_run(a)                                              # 再跑一遍：有正常记录的跳过；重跑过仍故障的不再跑
    assert len(calls) == n and "保留现状，请人工查看" in capsys.readouterr().out
    (root / "runs_ac2" / ".lock_m1").mkdir()                   # 同一个模型不能两个进程同时跑
    with pytest.raises(SystemExit, match="已有一个进程"):
        RS.cmd_run(a)
    with pytest.raises(SystemExit, match="没有模型"):
        RS.cmd_run(SimpleNamespace(label="other", tier="all", srun_args="", dry_run=False))


def test_run_without_record_is_not_counted_as_done(tmp_path, monkeypatch, capsys):
    """运行框架一启动就退出、没有留下 meta.json：不能算完成（全流程预演时发现原先算进了"完成"）。"""
    root = tmp_path / "repo"
    (root / "bench_out_ac").mkdir(parents=True)
    monkeypatch.setattr(RS, "ROOT", root)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(tmp_path / "private"))
    monkeypatch.setenv("FAKE_KEY", "x")
    (root / "bench_out_ac" / "models_ac2.json").write_text(json.dumps([dict(label="m1", model="m1", base_url="u", extra=None, key_env="FAKE_KEY")]))
    (root / "bench_out_ac" / "run_plan.json").write_text(json.dumps(dict(models=["m1"], per_model=RS.build_plan([1], []))))
    ok = []

    def fake_launch(cfg, item, sandbox, out, a):
        if item["rep"] == 2 and item["tier"] == "main" and not ok:      # 第一次启动时这一项什么都没留下
            return 1
        out.mkdir(parents=True, exist_ok=True)
        (out / "meta.json").write_text(json.dumps(dict(stop_reason="submit")))
        return 0
    monkeypatch.setattr(RS, "launch", fake_launch)
    a = SimpleNamespace(label="m1", tier="all", srun_args="", dry_run=False)
    with pytest.raises(SystemExit):
        RS.cmd_run(a)
    out = capsys.readouterr().out
    assert "没有留下记录 1" in out and "本次完成 4" in out and not (root / "runs_ac2" / ".lock_m1").exists()
    ok.append(1)
    RS.cmd_run(a)                                                       # 再启动：只补跑那一项
    assert "本次完成 1，已有记录跳过 4" in capsys.readouterr().out
