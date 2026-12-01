"""敏感性分析已有输出的事后核对（只读，不求解，不改任何文件）。

用途：补充分析的作业是用审阅之前的程序跑的。文档 17 第 9 节补的几项防护，这里对着已有的输出逐题核对：
  1 S4 实际改动的机组是不是恰好原始算例里下限为正的那两台，别的机组没有被动过
  2 每个改动后的题目目录里，同一条规则在几个文件里的记录一致（按写明的绝对误差）
  3 冻结参考容量是有限正数，并且等于基准方案自己的容量
  4 有没有哪个取值的五次求解全部出错（那是计算异常，不是"没有找到合规方案"）
  5 高于冻结参考值的方案在名义约束下能否确认；不能确认时，较小的候选可能被旧程序漏掉，这道题要用新程序重跑敏感性分析
  6 报告的方案里有没有余量为负（容差之内略超名义限额）的约束种类

  python scripts/ac_sens_postcheck.py --task AC11
保留题（AC5x）只显示通过与否和问题的种类，不显示任何数值。有需要处理的情况时以非零状态退出。
"""
import argparse
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import ac_supplement as SUP                                # noqa: E402
from gdbench import ac_band as B                           # noqa: E402
from gdbench import ac_sens as SENS                        # noqa: E402
from gdbench.ac_dual import DualVerifier                   # noqa: E402

EXPECTED_S4 = {"gen_0", "gen_1"}                           # 文档 17：MATPOWER 母线 30、32 上的两台


def check(task_id) -> tuple:
    """返回 (要处理的问题, 只需知悉的说明)。文字里没有容量之类的数值。"""
    tdir, kf, out, hidden, key = SUP.open_task(task_id)
    sf, vroot, bad, notes = out / "sens.json", out / "sens_variants", [], []
    if not sf.is_file():
        return ["还没有敏感性分析的结果"], []
    r = json.loads(sf.read_text(encoding="utf-8"))
    if r.get("task_file_hashes") != key["hashes"]:
        return ["结果文件不是针对当前这道冻结的题算出来的"], []
    # 3
    f, p = float(key["reference_frozen"]["dc_mw"]), float(key["reference_frozen"]["plan"]["dc_mw"])
    if not (math.isfinite(f) and f > 0 and abs(f - p) <= 1e-9 and abs(float(r["frozen_reference_mw"]) - f) <= 1e-9):
        bad.append("冻结参考容量不是有限正数，或与基准方案、结果文件里记的不一致")
    # 1、2
    base = pd.read_csv(tdir / "generators_ac.csv").set_index("unit_id")
    positive = set(base.index[base.q_min_mvar > 0])
    if positive != EXPECTED_S4:
        bad.append(f"下限为正的机组是 {sorted(positive)}，不是文档 17 写的 {sorted(EXPECTED_S4)}")
    for name, _ in SENS.CASES:
        d = vroot / name
        if not d.is_dir():
            notes.append(f"{name}：改动后的题目目录已不在，第 1、2 项无法核对")
            continue
        try:
            SENS.check_consistent(d)
        except SystemExit:
            bad.append(f"{name}：几个文件里的同一条规则不一致")
        g = pd.read_csv(d / "generators_ac.csv").set_index("unit_id")
        changed = set(g.index[(g.q_min_mvar - base.q_min_mvar).abs() > 1e-9])
        want = positive if name == "S4_qmin_0" else set()
        if changed != want or (name == "S4_qmin_0" and not (g.loc[sorted(positive), "q_min_mvar"] == 0).all()):
            bad.append(f"{name}：无功下限被改动的机组是 {sorted(changed)}，应当是 {sorted(want)}")
        others = [c for c in g.columns if c != "q_min_mvar"]
        if not g[others].equals(base[others]):
            bad.append(f"{name}：机组文件里无功下限之外的内容被改动了")
    # 4、6
    for name, row in r["cases"].items():
        n_err = sum(1 for x in row["runs"] if x.get("error"))
        if n_err == len(row["runs"]) and not row["found"]:
            bad.append(f"{name}：五次求解全部出错，是计算异常，不能写成没有找到合规方案")
        elif n_err:
            notes.append(f"{name}：{n_err} 次求解出错，其余正常")
        if row["found"] and not any(x.get("converged") and x.get("dual_status") == "feasible" for x in row["runs"]):
            notes.append(f"{name}：没有一次求解达到重启的停止条件（报告值来自保留的方案，或只是已确认合规的方案里最高的）")
        over = sorted({k for side in ("by_kind_a", "by_kind_b") for k, v in (row.get(side) or {}).items() if v.get("margin", 0) < 0})
        if over:
            notes.append(f"{name}：报告的方案在容差之内略超名义限额的约束种类 {over}")
    # 5
    dual = DualVerifier(tdir)
    for b in r.get("better_than_frozen", []):
        if not B.level_ok(B.confirm(tdir, dual, b["plan"]), 0.0):
            bad.append(f"{b['case']}：高于冻结参考值的方案没有通过名义约束的确认；较小的候选可能被漏掉，这道题需要用新程序重跑敏感性分析")
    if not r.get("better_than_frozen"):
        notes.append("没有高于冻结参考值的方案，第 5 项不涉及")
    return bad, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    a = ap.parse_args()
    bad, notes = check(a.task)
    for n in notes:
        print("  说明：", n)
    for b in bad:
        print("  需要处理：", b)
    print(f"{a.task}：" + ("事后核对通过。" if not bad else f"有 {len(bad)} 处需要处理。"))
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
