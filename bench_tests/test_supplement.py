"""补充分析的执行脚本（scripts/ac_supplement.py）走一遍流程。用两回线手算算例充当一道正式题。"""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from gdbench import ac_grade2
from gdbench import ac_oracle as O
from gdbench import ac_suite as S
from gdbench import audit_cases as C
from gdbench.acnlp import FastAC
from gdbench.acopt import ACModel

spec = importlib.util.spec_from_file_location("supp", Path(__file__).resolve().parents[1] / "scripts" / "ac_supplement.py")
SP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SP)


def make_task(tdir, kfile, tid, public):
    C.two_bus(tdir, 0.01, 0.10, with_unit=True)
    t = json.loads((tdir / "task_ac.json").read_text(encoding="utf-8"))
    t["task_id"] = tid
    (tdir / "task_ac.json").write_text(json.dumps(t), encoding="utf-8")
    m = ACModel.from_dir(tdir)
    r = O.solve_with_restarts(m, FastAC(m), "nlp", O.start_point(m, "flat"))
    return S.write_key(kfile, tdir, dict(dc_mw=r["dc_mw"], plan=r["plan"], method="nlp", start="flat"), category="测试", public=public)


def fake_sensitivity(task_dir, reference_plan, frozen, work_dir, workers=1, log=lambda s: None):
    """敏感性分析的替身：真的跑一遍要几分钟（见 test_ac_sens.py），这里只检查执行脚本的流程。"""
    case = dict(label="替身", found=True, dc_mw=frozen, change_rel=0.0, binding_kinds=["voltage"], wording="x", runs=[])
    return dict(frozen_reference_mw=float(frozen), cases={"S1_pf_1.00": case}, problems=[], notes=[], better_than_frozen=[], ok=True)


def test_public_and_holdout_runs(tmp_path, monkeypatch, capsys):
    root, priv = tmp_path / "repo", tmp_path / "private"
    monkeypatch.setattr(SP, "ROOT", root)
    monkeypatch.setattr(SP.SENS, "sensitivity", fake_sensitivity)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(priv))
    key = make_task(root / "bench_out_ac" / "tasks" / "AC11", root / "bench_out_ac" / "keys" / "AC11.json", "AC11", True)
    make_task(priv / "tasks" / "AC51", priv / "keys" / "AC51.json", "AC51", False)
    frozen = key["reference_frozen"]["dc_mw"]

    SP.cmd_questions(SimpleNamespace(task="AC11"))
    r = json.loads((root / "results" / "ac_supplement" / "AC11" / "ladder.json").read_text(encoding="utf-8"))
    assert r["capacities"]["ok"] and set(r["questions"]) == {"DC_A", "DC_B"}
    qb = r["questions"]["DC_B"]
    assert qb["applicable"] and set(qb["q2"]) == {"A_original_setpoints", "B_reference_setpoints"} and qb["q3"]["tries"]
    assert qb["q3"]["found"] == (qb["q3"]["plan"] is not None) and "dual" in qb["q2"]["A_original_setpoints"]

    assert r["task_file_hashes"] == key["hashes"] and r["capacities"]["seconds"] and r["capacities"]["DC_B"]["binding_all"]      # 哈希、用时、起作用的约束都存了
    kfile = root / "bench_out_ac" / "keys" / "AC11.json"
    SP.cmd_band(SimpleNamespace(task="AC11"))
    assert json.loads(kfile.read_text(encoding="utf-8")) == key                                             # 各项分析自己不改 key
    band = json.loads((root / "results" / "ac_supplement" / "AC11" / "band.json").read_text(encoding="utf-8"))
    assert band["task_file_hashes"] == key["hashes"] and len(band["candidates"]) >= 7 and band["levels"][1]["confirm"]["dual"]["status"] == "feasible"
    assert set(band["levels"][1]["confirm"]["by_kind_a"]) >= {"voltage", "branch", "unit_q", "slack_q", "slack_p"}
    with pytest.raises(SystemExit, match="还没有敏感性"):       # 三项结果缺一项就不汇总
        SP.cmd_finalize(SimpleNamespace(task="AC11"))
    SP.cmd_sens(SimpleNamespace(task="AC11", workers=1))
    sens = json.loads((root / "results" / "ac_supplement" / "AC11" / "sens.json").read_text(encoding="utf-8"))
    assert sens["task_file_hashes"] == key["hashes"] and sens["task_id"] == "AC11"
    assert json.loads(kfile.read_text(encoding="utf-8")) == key
    SP.cmd_finalize(SimpleNamespace(task="AC11"))
    k2 = json.loads(kfile.read_text(encoding="utf-8"))
    assert k2["reference_frozen"] == key["reference_frozen"] and k2["hashes"] == key["hashes"]            # 冻结的两项不动
    assert k2["band"]["width_mw"] > 0 and k2["reference_best_known"]["dc_mw"] > frozen                     # 名义档略高于留了缓冲的参考容量
    g = ac_grade2.classify(root / "bench_out_ac" / "tasks" / "AC11", k2, json.dumps(key["reference_frozen"]["plan"]).encode())
    assert g["category"] == "pass" and g["ratio"] == 1.0 and g["ratio_best_known"] < 1.0                   # 判分仍按冻结参考容量；并列的比值用最佳已知

    h = k2["best_known_history"][-1]
    assert h["replaced_mw"] == frozen and h["trace"]["file"] in ("band.json", "ladder.json") and len(h["trace"]["sha256"]) == 64 and "git" in h["trace"]
    assert set(k2["supplement_finalized"]) == {"git", "band_sha256", "ladder_sha256", "sens_sha256"}

    # 最佳已知可行解只升不降：先人为放进一个更高的数，再跑一遍汇总，它不能被容差带的名义档盖回去
    high = dict(k2, reference_best_known=dict(k2["reference_best_known"], dc_mw=k2["reference_best_known"]["dc_mw"] + 5.0, start="人为放入"))
    kfile.write_text(json.dumps(high), encoding="utf-8")
    SP.cmd_finalize(SimpleNamespace(task="AC11"))
    k3 = json.loads(kfile.read_text(encoding="utf-8"))
    assert k3["reference_best_known"]["start"] == "人为放入" and len(k3["best_known_history"]) == len(k2["best_known_history"])
    assert not S.update_best_known(k3, frozen - 1.0, dict(dc_mw=frozen - 1.0), "更低的方案")
    top = k3["reference_best_known"]["dc_mw"] + 1.0
    with pytest.raises(SystemExit, match="不一致"):               # 登记的容量与方案里的容量不一致：拒绝
        S.update_best_known(k3, top, dict(dc_mw=top - 0.5), "数字对不上")
    assert S.update_best_known(k3, top, dict(dc_mw=top), "更高的方案", method="model", trace=dict(run="x"))
    assert k3["best_known_history"][-1]["source"] == "更高的方案" and k3["reference_best_known"]["method"] == "model"

    # 结果文件不是针对当前这道题的，或者里面写的数与方案对不上：汇总一律拒绝或不采信
    out = root / "results" / "ac_supplement" / "AC11"
    good_band, good_ladder = (out / "band.json").read_text(encoding="utf-8"), (out / "ladder.json").read_text(encoding="utf-8")
    kfile.write_text(json.dumps(key), encoding="utf-8")            # 回到出题时的 key
    for fname, text, change, msg in (
            ("band.json", good_band, lambda r: r.update(task_file_hashes=dict(r["task_file_hashes"], **{"network.json": "0" * 64})), "哈希"),
            ("band.json", good_band, lambda r: r.update(task_id="AC12"), "题号"),
            ("ladder.json", good_ladder, lambda r: r.update(frozen_reference_mw=r["frozen_reference_mw"] + 1), "参考容量"),
            ("ladder.json", good_ladder, lambda r: r["capacities"]["problems"].append("人为加的一条"), "核对不符")):
        r = json.loads(text)
        change(r)
        (out / fname).write_text(json.dumps(r), encoding="utf-8")
        with pytest.raises(SystemExit, match=msg):
            SP.cmd_finalize(SimpleNamespace(task="AC11"))
        (out / fname).write_text(text, encoding="utf-8")
        assert json.loads(kfile.read_text(encoding="utf-8")) == key                               # 被拒绝时 key 没有被动过
    r = json.loads(good_band)                                      # 结果文件里声称的容量被改成 999，方案本身没变：只认方案自己的容量
    r["best_known_nominal_any_mw"] = 999.0
    (out / "band.json").write_text(json.dumps(r), encoding="utf-8")
    SP.cmd_finalize(SimpleNamespace(task="AC11"))
    assert json.loads(kfile.read_text(encoding="utf-8"))["reference_best_known"]["dc_mw"] == k2["reference_best_known"]["dc_mw"]
    (out / "band.json").write_text(good_band, encoding="utf-8")
    (out / "ladder.json").rename(out / "ladder.bak")               # 缺一份结果：不做正式汇总
    with pytest.raises(SystemExit, match="还没有"):
        SP.cmd_finalize(SimpleNamespace(task="AC11"))
    (out / "ladder.bak").rename(out / "ladder.json")

    # 题目文件被改动过：补充分析在计算之前就停下
    kfile.write_text(json.dumps(k2), encoding="utf-8")
    lim = root / "bench_out_ac" / "tasks" / "AC11" / "limits_ac.csv"
    orig = lim.read_text(encoding="utf-8")
    lim.write_text(orig + " ", encoding="utf-8")
    for cmd in (SP.cmd_questions, SP.cmd_band, SP.cmd_finalize):
        with pytest.raises(SystemExit, match="不一致"):
            cmd(SimpleNamespace(task="AC11"))
    lim.write_text(orig, encoding="utf-8")

    capsys.readouterr()
    SP.cmd_questions(SimpleNamespace(task="AC51"))
    SP.cmd_band(SimpleNamespace(task="AC51"))
    SP.cmd_sens(SimpleNamespace(task="AC51", workers=1))
    SP.cmd_finalize(SimpleNamespace(task="AC51"))
    shown = capsys.readouterr().out
    assert shown.strip().splitlines() == ["AC51：离线对照完成，结果在不公开目录里。", "AC51：容差带完成，结果在不公开目录里。",
                                           "AC51：敏感性分析完成，结果在不公开目录里。", "AC51：key 已更新并列报告用的内容。"]
    assert (priv / "supplement" / "AC51" / "sens.json").is_file()
    assert (priv / "supplement" / "AC51" / "ladder.json").is_file() and (priv / "supplement" / "AC51" / "band.json").is_file()
    assert not any("AC51" in str(p) for p in root.rglob("*"))


def test_capacities_table_checks_against_frozen_a(tmp_path, monkeypatch, capsys):
    from gdbench.ac_dc_capacity import dc_n1_capacity
    root, res = tmp_path / "repo", tmp_path / "res"
    root.mkdir()
    monkeypatch.setattr(SP, "ROOT", root)
    inst = res / "L0.90" / "bus01" / "instance"
    C.two_bus(inst, 0.01, 0.10, with_unit=True)
    a_val = dc_n1_capacity(inst)
    (inst.parent / "bus.json").write_text(json.dumps(dict(bus=1, A_dc_n1=a_val)), encoding="utf-8")
    SP.cmd_capacities(SimpleNamespace(level=0.90, results=str(res), buses="1"))
    assert "DC-B 与冻结的 A 相同" in capsys.readouterr().out
    out = json.loads((root / "results" / "ac_supplement" / "ladder_L0.90.json").read_text(encoding="utf-8"))
    assert out["complete"] and out["expected_buses"] == [1] and out["buses"]["1"]["seconds"]
    assert set(out["buses"]["1"]["instance_file_hashes"]) >= {"network.json", "limits_ac.csv"} and out["outside_expected"] == {}
    capsys.readouterr()
    with pytest.raises(SystemExit):                            # 预期的是母线 5，目录里只有母线 1：缺的报出来，多出来的不计入正式结果
        SP.cmd_capacities(SimpleNamespace(level=0.90, results=str(res), buses="5"))
    o2 = json.loads((root / "results" / "ac_supplement" / "ladder_L0.90.json").read_text(encoding="utf-8"))
    assert o2["buses"] == {} and list(o2["outside_expected"]) == ["1"] and o2["missing_buses"] == [5]
    SP.cmd_capacities(SimpleNamespace(level=0.90, results=str(res), buses="1"))
    capsys.readouterr()
    with pytest.raises(SystemExit):                            # 应有 39 条而只有 1 条：不完整，不能当作全网结果
        SP.cmd_capacities(SimpleNamespace(level=0.90, results=str(res), buses="all"))
    assert "结果不完整" in capsys.readouterr().out
    assert json.loads((root / "results" / "ac_supplement" / "ladder_L0.90.json").read_text(encoding="utf-8"))["complete"] is False
    (inst.parent / "bus.json").write_text(json.dumps(dict(bus=1, A_dc_n1=a_val + 0.5)), encoding="utf-8")
    with pytest.raises(SystemExit):
        SP.cmd_capacities(SimpleNamespace(level=0.90, results=str(res), buses="1"))
    assert "不是同一个数" in capsys.readouterr().out
    assert SP.same_capacity(None, float("nan")) and SP.same_capacity(None, None) and not SP.same_capacity(None, 1.0) and SP.same_capacity(1.0, 1.0 + 1e-9)
