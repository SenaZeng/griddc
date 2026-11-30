"""汇总 39 条母线重算的结果，按文档 13 第 3 节分类并列出公开题的选取结果。只读，不求解，不调用模型。

用法：python scripts/ac_recompute_collect.py [results/ac_recompute]
分类和选取的规则逐条照文档 13 第 3 节（已冻结）实现，不含任何可调参数。结果另存为 <目录>/summary.json。
"""
import json
import sys
from pathlib import Path

ANCHOR, BASE, LOW, HIGH_TRY = 27, 0.90, 0.85, (0.93, 0.92)
CLASSES = dict(voltage="电压主导", reactive="无功主导", common="共同影响", joint="联合放开才敏感", low="低敏感")


def classify(gv, gq, gb):
    if gv >= 0.05 and gv >= 2 * gq:
        return "voltage"
    if gq >= 0.05 and gq >= 2 * gv:
        return "reactive"
    if gv >= 0.05 and gq >= 0.05:
        return "common"
    if gv < 0.05 and gq < 0.05 and gb >= 0.10:
        return "joint"
    return "low"


def load(root):
    data = {}
    for f in sorted(Path(root).glob("L*/bus*/bus.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        row = dict(level=r["level"], bus=r["bus"], candidate=r["candidate"], classifiable=r["classifiable"], nesting_ok=r["nesting_ok"], A=r["A_dc_n1"],
                   **{k: r["problems"][k]["dc_mw"] for k in ("C", "CV", "CQ", "B")}, accepted={k: r["problems"][k]["accepted"] for k in ("C", "CV", "CQ", "B")},
                   GV=r.get("GV"), GQ=r.get("GQ"), GB=r.get("GB"))
        row["cls"] = classify(row["GV"], row["GQ"], row["GB"]) if row["classifiable"] else None
        data.setdefault(round(r["level"], 2), {})[r["bus"]] = row
    bg = {}
    for f in sorted(Path(root).glob("L*/background/background.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        bg[round(r["level"], 2)] = r["compliant_plan_found"]
    return data, bg


def select(data, bg):
    """文档 13 第 3 节的题目表，从上到下，先到先得。返回 [(类别, 负荷水平, 母线或 None, 说明)]。"""
    out, taken = [], set()

    def take(kind, level, bus, note=""):
        out.append((kind, level, bus, note))
        if bus is not None:
            taken.add((level, bus))

    def first(rows, key):
        for r in sorted(rows, key=lambda r: (key(r), r["bus"])):       # 平局取母线编号小者
            if (r["level"], r["bus"]) not in taken:
                return r
        return None

    base = data.get(BASE, {})
    a = base.get(ANCHOR)
    take("锚点", BASE, ANCHOR if a and a["candidate"] and bg.get(BASE) else None, "" if a and a["candidate"] and bg.get(BASE) else "母线 27 未通过验收或背景不合规")
    rows = [r for r in base.values() if r["classifiable"] and r["bus"] != ANCHOR]
    for cls in ("voltage", "reactive"):
        r = first([x for x in rows if x["cls"] == cls], lambda x: -max(x["GV"], x["GQ"]))
        take(f"约束类型：{CLASSES[cls]}", BASE, r["bus"] if r else None, "" if r else "该类为空")
    common = [x for x in rows if x["cls"] == "common"]
    r = first(common, lambda x: -max(x["GV"], x["GQ"])) if common else first([x for x in rows if x["cls"] == "joint"], lambda x: -x["GB"])
    take("约束类型：第三条（共同影响；该类为空时取联合放开才敏感）", BASE, r["bus"] if r else None, "" if r else "两类都为空")
    lo = data.get(LOW, {}).get(ANCHOR)
    ok = bool(lo and lo["candidate"] and bg.get(LOW))
    take("负荷水平 0.85", LOW, ANCHOR if ok else None, "" if ok else "未通过背景可行性或参考解验收，或还没有算")
    high = None
    for lv in HIGH_TRY:
        h = data.get(lv, {}).get(ANCHOR)
        if bg.get(lv) and h and h["candidate"]:
            high = lv
            break
    take("负荷水平：高负荷点", high, ANCHOR if high else None, "" if high else "0.93 和 0.92 都不满足条件，或还没有算")
    ctrl = [x for x in base.values() if x["classifiable"] and x["cls"] == "low" and x["GB"] <= 0.05 and x["A"] > 0]
    r = first(ctrl, lambda x: x["GB"])
    take("对照", BASE, r["bus"] if r else None, f"|A−C|/A = {abs(r['A'] - r['C']) / r['A']:.4f}" if r else "没有符合条件的位置")
    if high and len(data.get(high, {})) == 39:
        r = first([x for x in data[high].values() if x["candidate"] and 0 < x["C"] <= 50], lambda x: x["C"])
        take("低参考容量", high, r["bus"] if r else None, "" if r else "该水平下没有 C 不超过 50 MW 的候选")
    else:
        take("低参考容量", high, None, "高负荷点空缺，或该水平下 39 条母线还没有算完")
    return out


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "results/ac_recompute")
    data, bg = load(root)
    f = lambda x, w=9, p=3: "-".rjust(w) if x is None else f"{x:{w}.{p}f}"
    for lv in sorted(data):
        rows = data[lv]
        print(f"\n== 负荷水平 {lv:.2f}：已算 {len(rows)} 条母线；0 MW 背景电网 {'找到合规方案' if bg.get(lv) else '没有找到合规方案' if lv in bg else '未检查'}")
        print("母线         A         C        CV        CQ         B     GV      GQ      GB   验收(C/CV/CQ/B) 嵌套  类别")
        for b in sorted(rows):
            r = rows[b]
            acc = "".join("✔" if r["accepted"][k] else "✘" for k in ("C", "CV", "CQ", "B"))
            print(f"{b:4d} {f(r['A'])} {f(r['C'])} {f(r['CV'])} {f(r['CQ'])} {f(r['B'])} {f(r['GV'], 7)} {f(r['GQ'], 7)} {f(r['GB'], 7)}   {acc:>8s}      {'✔' if r['nesting_ok'] else '✘'}    "
                  f"{CLASSES[r['cls']] if r['cls'] else ('不是候选' if not r['candidate'] else '不参加分类')}")
        n = {c: sum(1 for r in rows.values() if r["cls"] == c) for c in CLASSES}
        print("   各类数目：" + "，".join(f"{CLASSES[c]} {n[c]}" for c in CLASSES) + f"；不是候选 {sum(1 for r in rows.values() if not r['candidate'])}")
    sel = select(data, bg)
    print("\n== 公开题的选取（文档 13 第 3 节，从上到下，先到先得）")
    for kind, lv, bus, note in sel:
        print(f"   {kind}：" + (f"负荷水平 {lv:.2f}，母线 {bus}" if bus is not None else "空缺") + (f"　{note}" if note else ""))
    if len(data.get(BASE, {})) < 39:
        print(f"\n注意：负荷水平 {BASE:.2f} 只算完 {len(data.get(BASE, {}))} 条母线，以上选取不是最终结果。")
    (root / "summary.json").write_text(json.dumps(dict(levels={str(k): v for k, v in data.items()}, background={str(k): v for k, v in bg.items()}, selection=sel),
                                                  ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
