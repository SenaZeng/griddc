"""新题组的出题程序（gdbench/ac_suite.py）：保留题的负荷扰动和种子、候选种子的取舍、key、冻结哈希。"""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandapower as pp
import pytest

from gdbench import ac_grade2
from gdbench import ac_suite as S
from gdbench import audit_cases as C

spec = importlib.util.spec_from_file_location("collect", Path(__file__).resolve().parents[1] / "scripts" / "ac_recompute_collect.py")
COL = importlib.util.module_from_spec(spec)
spec.loader.exec_module(COL)


def test_seed_derivation_is_fixed_and_separated():
    a = [S.derive_seed("secret", "AC52", k) for k in range(20)]
    assert a == [S.derive_seed("secret", "AC52", k) for k in range(20)] and len(set(a)) == 20
    assert a[0] != S.derive_seed("secret", "AC53", 0) and a[0] != S.derive_seed("other", "AC52", 0)


def test_load_perturbation_properties():
    p = np.array([100.0, 250.0, 30.0, 520.0, 8.0])
    f = S.load_factors(7, p)
    assert abs((p * f).sum() - p.sum()) < 1e-9                                  # 总有功不变
    assert np.all(f > 0.9 / 1.1 - 1e-12) and np.all(f < 1.1 / 0.9 + 1e-12)       # 归一之后可能略超出 ±10%，但不会超出这个范围
    assert np.allclose(f, S.load_factors(7, p)) and not np.allclose(f, S.load_factors(8, p))
    assert f.std() > 0.01                                                        # 确实扰动了


def test_holdout_instance_keeps_totals_and_power_factors(tmp_path):
    pub = S.make_instance(tmp_path / "p", "AC12", 15, 0.90)
    hold = S.make_instance(tmp_path / "h", "AC52", 15, 0.90, seed=S.derive_seed("m", "AC52", 0))
    assert pub["task"]["task_id"] == "AC12" and hold["task"]["task_id"] == "AC52" and hold["task"]["bus"] == 15 and hold["task"]["load_level"] == 0.90
    a, b = pp.from_json(str(tmp_path / "p" / "network.json")), pp.from_json(str(tmp_path / "h" / "network.json"))
    assert abs(b.load.p_mw.sum() - a.load.p_mw.sum()) < 1e-6 and abs(hold["total_p_mw"] - pub["total_p_mw"]) < 1e-6
    ratio = b.load.p_mw.values / a.load.p_mw.values
    assert ratio.std() > 0.01 and np.allclose(b.load.q_mvar.values, a.load.q_mvar.values * ratio)      # 每个负荷的有功和无功同比例变化
    for name in ("limits_ac.csv", "generators_ac.csv"):                                                 # 设备数据不动
        assert (tmp_path / "p" / name).read_bytes() == (tmp_path / "h" / name).read_bytes()
    assert "seed" not in (tmp_path / "h" / "task_ac.json").read_text(encoding="utf-8")                  # 题目文件里不留种子
    # 公开题的物理数据与 AC01 出题程序生成的完全相同，只有题号不同
    from gdbench.ac_instance import write_ac_instance
    write_ac_instance(tmp_path / "o", 15, dict(load_level=0.90))
    assert (tmp_path / "o" / "network.json").read_bytes() == (tmp_path / "p" / "network.json").read_bytes()


def hold(C_=100.0, gv=0.3, gq=0.01, gb=0.4, A=500.0, candidate=True, classifiable=True):
    return dict(candidate=candidate, classifiable=classifiable, GV=gv, GQ=gq, GB=gb, A_dc_n1=A, problems=dict(C=dict(dc_mw=C_)))


def test_holdout_verdict_rules():
    v = lambda kind, cls, h, bg=True: S.holdout_verdict(kind, cls, h, bg, COL.classify)
    assert v("type", "voltage", hold())[0]
    assert v("type", "voltage", hold(), bg=False) == (False, "背景电网在 0 MW 时没有找到合规方案")
    assert v("type", "voltage", hold(candidate=False))[1].startswith("参考解验收未通过")
    assert v("type", "reactive", hold())[1] == "物理类别与配对的公开题不同"
    assert v("type", "voltage", hold(classifiable=False))[1].startswith("对照问题验收未通过")
    assert v("anchor", "voltage", hold())[0] and v("level", "voltage", hold(gv=0.0, gq=0.0, gb=0.0))[1] == "物理类别与配对的公开题不同"
    assert v("anchor", None, hold(classifiable=False))[0]                         # 公开题自己没有类别：只要求背景合规和参考解验收
    assert v("control", "low", hold(gv=0.0, gq=0.0, gb=0.04))[0]
    assert not v("control", "low", hold(gv=0.0, gq=0.0, gb=0.06))[0] and not v("control", "low", hold(gv=0.0, gq=0.0, gb=0.01, A=0.0))[0]
    assert v("lowcap", None, hold(C_=50.0, classifiable=False))[0] and not v("lowcap", None, hold(C_=50.01))[0]


def test_key_roundtrip_with_grading(tmp_path):
    """key 写出来之后，判分程序能直接用；参考方案不合规时拒绝写入；题面里出现参考容量时拒绝生成隔离副本。"""
    C.two_bus(tmp_path / "t", 0.01, 0.10)
    t = json.loads((tmp_path / "t" / "task_ac.json").read_text(encoding="utf-8"))
    t["task_id"] = "AC11"
    (tmp_path / "t" / "task_ac.json").write_text(json.dumps(t), encoding="utf-8")
    S.write_prompt(tmp_path / "t", "（原始算例的有功和无功同时乘以 0.90）")
    plan = lambda dc: dict(dc_mw=dc, p_mw={}, vm_pu={"ext_grid_0": 1.05})
    key = S.write_key(tmp_path / "k.json", tmp_path / "t", dict(dc_mw=200.0, plan=plan(200.0), method="hand", start="hand"), category="锚点", public=True,
                      physical_class="voltage", band=dict(width_mw=0.1))
    assert key["task_id"] == "AC11" and key["protocol"] == 2 and key["public"] is True and key["reference_best_known"]["dc_mw"] == 200.0
    assert set(key["hashes"]) == {"prompt.md", "network.json", "generators_ac.csv", "limits_ac.csv", "task_ac.json"}
    assert ac_grade2.classify(tmp_path / "t", key, json.dumps(plan(230.0)).encode())["category"] == "pass"
    assert ac_grade2.classify(tmp_path / "t", key, json.dumps(plan(150.0)).encode())["category"] == "conservative"
    with pytest.raises(SystemExit, match="合并判定"):
        S.write_key(tmp_path / "k2.json", tmp_path / "t", dict(dc_mw=300.0, plan=plan(300.0), method="x", start="x"), category="锚点", public=True)
    sb = S.write_sandbox(tmp_path / "t", tmp_path / "sb", forbidden=("200.0",))
    assert sorted(p.name for p in sb.iterdir()) == sorted(S.MODEL_FILES) and "AC11" in (sb / "prompt.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="不应出现"):
        S.write_sandbox(tmp_path / "t", tmp_path / "sb2", forbidden=("AC11",))


def test_commitment_hides_holdout_but_binds_it():
    pub = {"AC11": {"network.json": "aa"}}
    hl = [dict(task_id="AC52", files={"network.json": "bb"}, reference_sha256="cc"), dict(task_id="AC51", files={"network.json": "dd"}, reference_sha256="ee")]
    c = S.commitment(pub, hl, "salt")
    assert c["public"] == pub and c["n_holdout"] == 2 and len(c["holdout_commitment"]) == 64
    assert "bb" not in json.dumps(c) and "AC52" not in json.dumps(c)                       # 提交的内容里没有保留题的任何数据
    assert c["holdout_commitment"] == S.commitment(pub, hl[::-1], "salt")["holdout_commitment"]      # 与清单的顺序无关
    assert c["holdout_commitment"] != S.commitment(pub, hl, "other")["holdout_commitment"]
    hl[0]["files"]["network.json"] = "bx"
    assert c["holdout_commitment"] != S.commitment(pub, hl, "salt")["holdout_commitment"]            # 改动任何一处都会变


def test_build_suite_end_to_end_with_stubbed_solver(tmp_path, monkeypatch, capsys):
    """出题脚本的三个子命令走一遍。求解部分用替身（只解一次完整问题），检查的是流程：文件放在哪里、屏幕上显示什么、提交的文件里有什么。"""
    import shutil
    from types import SimpleNamespace
    from gdbench import ac_oracle as O
    from gdbench.acnlp import FastAC
    from gdbench.acopt import ACModel
    spec2 = importlib.util.spec_from_file_location("build", Path(__file__).resolve().parents[1] / "scripts" / "ac_build_suite.py")
    BS = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(BS)
    root, priv = tmp_path / "repo", tmp_path / "private"
    (root / "bench_out_ac").mkdir(parents=True)
    monkeypatch.setattr(BS, "ROOT", root)
    monkeypatch.setenv("GRIDDC_PRIVATE", str(priv))

    def solve(inst):
        m = ACModel.from_dir(inst)
        x = FastAC(m).nlp(O.start_point(m, "flat"), margin=O.MARGIN)[0]
        plan = m.unpack(x)
        return dict(candidate=True, classifiable=False, nesting_ok=True, A_dc_n1=500.0, versions={}, GV=None, GQ=None, GB=None,
                    problems={k: dict(dc_mw=float(x[0]), plan=plan, from_run=["nlp", "flat"], checks={}, rounds=1, n_good=10, accepted=True) for k in ("C", "CV", "CQ", "B")})
    # 一份人造的重算结果：只有锚点一题（母线 27，负荷水平 0.90），其余七行空缺
    res = tmp_path / "results"
    inst = res / "L0.90" / "bus27" / "instance"
    from gdbench.ac_instance import write_ac_instance
    write_ac_instance(inst, 27, dict(load_level=0.90))
    bj = solve(inst)
    (res / "L0.90" / "bus27" / "bus.json").write_text(json.dumps(bj, default=float), encoding="utf-8")
    sel = [["锚点", 0.90, 27, ""]] + [[f"第 {i} 行", 0.90, None, "空缺"] for i in range(2, 9)]
    (res / "summary.json").write_text(json.dumps(dict(levels={"0.9": {"27": dict(cls=None)}}, background={"0.9": True}, selection=sel)), encoding="utf-8")

    BS.cmd_public(SimpleNamespace(results=str(res)))
    assert (root / "bench_out_ac" / "tasks" / "AC11" / "prompt.md").is_file() and (root / "sandbox_ac" / "AC11" / "network.json").is_file()
    key = json.loads((root / "bench_out_ac" / "keys" / "AC11.json").read_text(encoding="utf-8"))
    assert key["public"] is True and abs(key["reference_frozen"]["dc_mw"] - 274.8203) < 1e-3 and key["category"] == "锚点"
    idx = json.loads((root / "bench_out_ac" / "suite_public.json").read_text(encoding="utf-8"))
    assert len(idx) == 1 and "reference" not in json.dumps(idx) and "plan" not in json.dumps(idx)

    with pytest.raises(SystemExit, match="master_seed"):                       # 没有主种子就不出保留题
        BS.cmd_holdout(SimpleNamespace(number=1, workers=1))
    priv.mkdir(exist_ok=True)
    (priv / "master_seed").write_text("m" * 64, encoding="utf-8")
    (priv / "commit_salt").write_text("s" * 64, encoding="utf-8")

    def fake_load(name):
        if name == "ac_recompute_collect":
            return COL
        def background(a, log):
            d = Path(a.out) / f"L{a.level:.2f}" / "background"
            (d / "background.json").write_text(json.dumps(dict(compliant_plan_found=True)), encoding="utf-8")
        def position(a, log):
            d = Path(a.out) / f"L{a.level:.2f}" / f"bus{a.bus:02d}"
            log("替身求解的日志")
            (d / "bus.json").write_text(json.dumps(solve(d / "instance"), default=float), encoding="utf-8")
        return SimpleNamespace(background=background, position=position)
    monkeypatch.setattr(BS, "_load", fake_load)
    capsys.readouterr()
    BS.cmd_holdout(SimpleNamespace(number=1, workers=1))
    shown = capsys.readouterr().out
    assert "AC51 第 1 个候选种子：通过" in shown and "MW" not in shown and "274" not in shown        # 屏幕上不出现任何容量数值
    hk = json.loads((priv / "keys" / "AC51.json").read_text(encoding="utf-8"))
    assert hk["public"] is False and hk["notes"]["paired_with"] == "AC11" and hk["reference_frozen"]["dc_mw"] != key["reference_frozen"]["dc_mw"]
    assert "调整后的数值" in (priv / "tasks" / "AC51" / "prompt.md").read_text(encoding="utf-8") and (priv / "sandbox" / "AC51" / "prompt.md").is_file()
    assert not any("AC5" in str(p) for p in root.rglob("*"))                    # 仓库目录里没有保留题的任何文件
    assert (priv / "holdout" / "AC51" / "solve.log").read_text(encoding="utf-8").strip() == "替身求解的日志"
    with pytest.raises(SystemExit, match="空缺"):
        BS.cmd_holdout(SimpleNamespace(number=2, workers=1))

    BS.cmd_commit(SimpleNamespace())
    c = json.loads((root / "bench_out_ac" / "suite_commitment.json").read_text(encoding="utf-8"))
    assert set(c["public"]) == {"AC11"} and c["n_holdout"] == 1 and "AC51" not in json.dumps(c)
    hl = json.loads((priv / "holdout_list.json").read_text(encoding="utf-8"))
    assert S.commitment(c["public"], hl, "s" * 64)["holdout_commitment"] == c["holdout_commitment"]      # 用清单和随机串可以复算出同一个哈希

    monkeypatch.setenv("GRIDDC_PRIVATE", str(root / "inside"))                  # 不公开目录不允许放在仓库里
    with pytest.raises(SystemExit, match="不能放在仓库里"):
        BS.private_dir()


def test_best_known_rejects_missing_or_nonfinite_capacity():
    """评审的反例：方案里没有 dc_mw，或者是 NaN，原先的一致性比较恒为假，会被放过。"""
    import copy
    import pytest
    key = dict(reference_frozen=dict(dc_mw=100.0, plan=dict(dc_mw=100.0)))
    for dc, plan in ((120.0, {}), (float("nan"), dict(dc_mw=float("nan"))), (120.0, dict(dc_mw=float("nan"))), (float("inf"), dict(dc_mw=float("inf"))),
                     (120.0, dict(dc_mw=None)), (120.0, dict(dc_mw=121.0))):
        before = copy.deepcopy(key)
        with pytest.raises(SystemExit):
            S.update_best_known(key, dc, plan, "test")
        assert key == before
    assert S.update_best_known(key, 120.0, dict(dc_mw=120.0), "test") and key["reference_best_known"]["dc_mw"] == 120.0
    assert key["reference_frozen"]["dc_mw"] == 100.0

