"""重算结果的事后说明表：哪些位置的对照问题没有通过验收、差在哪一条、差多少。只读，不求解，不调用模型。

用法：python scripts/ac_recompute_posthoc.py [results/ac_recompute]

本表不用于选题，也不改变任何位置的正式类别。正式的验收和分类只有文档 13 第 2、3 节那一套，由 ac_recompute_collect.py 给出。
本表写于看到部分结果之后（文档 23 第 6 节有记录），回答一个问题：没有通过验收的位置，是不是只差"两种方法相差不超过 0.2%"这一条，
如果只看 nlp 一种方法的结果，这些位置按同样的阈值会落在哪一类。
"仅 nlp"的条件（事后定义，只用于本表）：该问题下 nlp 至少 3 个结果可行且达到停止条件，且 nlp 的最好值与第三好值相差不超过 0.2%。
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ac_recompute_collect import CLASSES, classify      # noqa: E402

NAMES = ("C", "CV", "CQ", "B")
NEST_TOL = 0.01        # 与 ac_recompute.py 的嵌套容差相同


def rel(a, b):
    return abs(a - b) / max(abs(a), 1e-9)


def nlp_only(problem):
    """一个问题只看 nlp：返回 (是否满足事后条件, nlp 最好值, nlp 最好与第三好的相对差)。"""
    v = sorted((r["dc_mw"] for r in problem["runs"] if r["method"] == "nlp" and r["found"] and r["converged"] and r.get("dual_status") == "feasible"), reverse=True)
    if len(v) < 3:
        return False, (v[0] if v else None), None
    return rel(v[0], v[2]) <= 0.002, v[0], rel(v[0], v[2])


def analyse(r):
    row = dict(level=r["level"], bus=r["bus"], classifiable=r["classifiable"], failed={}, nlp_ok=True, nlp={}, gap={}, best_from={})
    for k in NAMES:
        p = r["problems"][k]
        if not p["accepted"]:
            row["failed"][k] = sorted(c for c, ok in p["checks"].items() if not ok)
        ok, best, spread = nlp_only(p)
        row["nlp_ok"] &= ok
        row["nlp"][k] = best
        b = p["best_by_method"]
        row["gap"][k] = None if not (b.get("nlp") and b.get("slp")) else (b["nlp"] - b["slp"]) / b["nlp"]      # 正数表示 nlp 的值更大
        row["best_from"][k] = (p.get("from_run") or [None])[0]
    v = row["nlp"]
    have = all(v[k] is not None for k in NAMES)
    # 只看 nlp 的四个值是否满足嵌套关系（B ≥ CV ≥ C，B ≥ CQ ≥ C），容差与正式程序相同；不满足的不给事后类别（评审后补，2026-12-01）
    row["nlp_nesting_ok"] = bool(have and v["B"] >= v["CV"] - NEST_TOL and v["CV"] >= v["C"] - NEST_TOL and v["B"] >= v["CQ"] - NEST_TOL and v["CQ"] >= v["C"] - NEST_TOL)
    if row["nlp_ok"] and row["nlp_nesting_ok"] and v["C"] > 0:
        row["cls_nlp"] = classify((v["CV"] - v["C"]) / v["C"], (v["CQ"] - v["C"]) / v["C"], (v["B"] - v["C"]) / v["C"])
    else:
        row["cls_nlp"] = None
    row["cls_formal"] = classify(r["GV"], r["GQ"], r["GB"]) if r["classifiable"] else None
    return row


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "results/ac_recompute")
    rows = [analyse(json.loads(f.read_text(encoding="utf-8"))) for f in sorted(root.glob("L*/bus*/bus.json"))]
    print("事后说明表：不用于选题，不改变正式类别。")
    for lv in sorted({r["level"] for r in rows}):
        sub = [r for r in rows if r["level"] == lv]
        bad = [r for r in sub if r["failed"]]
        print(f"\n== 负荷水平 {lv:.2f}：{len(sub)} 条母线，其中 {len(bad)} 条有问题没有通过验收")
        if bad:
            print("母线  没通过的问题和原因                                         nlp 比 slp 大（相对）          只看 nlp 的类别")
        for r in bad:
            why = "；".join(f"{k}:{','.join(c.replace('_0p2pct', '').replace('_feasible', '') for c in cs)}" for k, cs in r["failed"].items())
            gap = " ".join(f"{k} {r['gap'][k]:+.4f}" if r["gap"][k] is not None else f"{k} -" for k in r["failed"])
            print(f"{r['bus']:4d}  {why:58s}  {gap:28s}  {CLASSES.get(r['cls_nlp'], '不满足事后条件')}")
        only_agree = sum(1 for r in bad if all(cs == ["methods_agree"] or cs == ["methods_agree_0p2pct"] for cs in r["failed"].values()))
        reasons = Counter(c for r in bad for cs in r["failed"].values() for c in cs)
        print(f"   没通过的原因计数（按问题计）：{dict(reasons)}；只差两种方法一致这一条的母线 {only_agree} 条")
        formal = Counter(r["cls_formal"] for r in sub if r["cls_formal"])
        nlp = Counter(r["cls_nlp"] for r in sub if r["cls_nlp"])
        same = sum(1 for r in sub if r["cls_formal"] and r["cls_nlp"] == r["cls_formal"])
        print("   正式类别：" + "，".join(f"{CLASSES[k]} {formal.get(k, 0)}" for k in CLASSES) + f"；不参加分类 {sum(1 for r in sub if not r['cls_formal'])}")
        print("   只看 nlp：" + "，".join(f"{CLASSES[k]} {nlp.get(k, 0)}" for k in CLASSES) + f"；不满足事后条件 {sum(1 for r in sub if not r['cls_nlp'])}")
        print(f"   已有正式类别的 {sum(formal.values())} 条里，只看 nlp 得到同一类别的 {same} 条")
        print(f"   只看 nlp 的四个值满足嵌套关系的 {sum(1 for r in sub if r['nlp_nesting_ok'])} 条（共 {len(sub)} 条）")
        src = Counter(r["best_from"][k] for r in sub for k in NAMES)
        print(f"   各问题的最好值出自：{dict(src)}")
    (root / "posthoc.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(f"\n已写入 {root / 'posthoc.json'}")


if __name__ == "__main__":
    main()
