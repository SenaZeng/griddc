"""文档 13 第 3 节的分类和选取规则（scripts/ac_recompute_collect.py）。用人造数据，预期结果按规则手工推出。"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("collect", Path(__file__).resolve().parents[1] / "scripts" / "ac_recompute_collect.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def row(level, bus, C, gv, gq, gb, A=500.0, candidate=True, classifiable=True):
    r = dict(level=level, bus=bus, candidate=candidate, classifiable=classifiable, nesting_ok=True, A=A, C=C, CV=C * (1 + gv), CQ=C * (1 + gq), B=C * (1 + gb), GV=gv, GQ=gq, GB=gb)
    r["cls"] = S.classify(gv, gq, gb) if classifiable else None
    return r


def test_classification_boundaries():
    assert S.classify(0.05, 0.025, 0.2) == "voltage"          # 恰好 5%，恰好 2 倍
    assert S.classify(0.05, 0.026, 0.2) == "low"              # 电压 5% 但不到无功的 2 倍，无功又不到 5%
    assert S.classify(0.10, 0.06, 0.2) == "common"
    assert S.classify(0.02, 0.10, 0.2) == "reactive"
    assert S.classify(0.04, 0.04, 0.10) == "joint"
    assert S.classify(0.04, 0.04, 0.099) == "low"


def test_selection_order_ties_and_empty_classes():
    base = {27: row(0.90, 27, 275, 0.35, 0.05, 0.49),
            3: row(0.90, 3, 300, 0.30, 0.01, 0.4), 5: row(0.90, 5, 300, 0.30, 0.02, 0.4), 4: row(0.90, 4, 300, 0.40, 0.0, 0.5, classifiable=False),
            8: row(0.90, 8, 200, 0.04, 0.04, 0.30), 9: row(0.90, 9, 200, 0.04, 0.04, 0.20),
            11: row(0.90, 11, 400, 0.0, 0.0, 0.01), 12: row(0.90, 12, 400, 0.0, 0.0, 0.01, A=0.0), 13: row(0.90, 13, 400, 0.01, 0.0, 0.04)}
    data = {0.90: base, 0.85: {27: row(0.85, 27, 500, 0.1, 0.1, 0.3)}, 0.93: {27: row(0.93, 27, 0.0, 0, 0, 0, candidate=False)},
            0.92: {b: row(0.92, b, 60 + b, 0, 0, 0) for b in range(39)}}
    data[0.92][27]["C"], data[0.92][30]["C"], data[0.92][31]["C"] = 20.0, 30.0, 30.0
    bg = {0.90: True, 0.85: True, 0.93: True, 0.92: True}
    sel = {k: (lv, b) for k, lv, b, _ in S.select(data, bg)}
    assert sel["锚点"] == (0.90, 27)
    assert sel["约束类型：电压主导"] == (0.90, 3)                      # 3 和 5 平局取编号小者；4 不参加分类；27 除外
    assert sel["约束类型：无功主导"] == (0.90, None)                   # 该类为空
    assert sel["约束类型：第三条（共同影响；该类为空时取联合放开才敏感）"] == (0.90, 8)     # 共同影响为空，取联合放开才敏感里 GB 最大者
    assert sel["负荷水平 0.85"] == (0.85, 27)
    assert sel["负荷水平：高负荷点"] == (0.92, 27)                     # 0.93 下 C 不为正，改用 0.92
    assert sel["对照"] == (0.90, 11)                                   # 11 和 12 的 GB 相同，12 的 A 不大于 0 被排除
    assert sel["低参考容量"] == (0.92, 30)                             # 母线 27 在 0.92 已被高负荷点占用，顺延；30 和 31 平局取小


def test_high_level_falls_back_and_can_be_vacant():
    data = {0.90: {27: row(0.90, 27, 275, 0.35, 0.05, 0.49)}, 0.93: {27: row(0.93, 27, 10, 0, 0, 0)}, 0.92: {27: row(0.92, 27, 10, 0, 0, 0)}}
    sel = {k: (lv, b) for k, lv, b, _ in S.select(data, {0.90: True, 0.93: False, 0.92: False})}
    assert sel["负荷水平：高负荷点"] == (None, None) and sel["低参考容量"] == (None, None)
    sel = {k: (lv, b) for k, lv, b, _ in S.select(data, {0.90: True, 0.93: True, 0.92: True})}
    assert sel["负荷水平：高负荷点"] == (0.93, 27) and sel["低参考容量"] == (0.93, None)        # 0.93 下 39 条母线还没有算完
