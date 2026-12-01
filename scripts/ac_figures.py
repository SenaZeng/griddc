"""39 条母线重算结果的图表。图的样式和口径在看到正式数据之前写定（2026-11-30），每张图中文、英文各出一份。

用法：python scripts/ac_figures.py <summary.json> [--level 0.90] [--out results/figures]
输入是 ac_recompute_collect.py 生成的 summary.json（只含容量表，不含任何方案）。只读，不求解。

三张图加一张表：
  图 1  各母线的五个容量（A、B、CV、CQ、C），按母线编号排列，不按数值排序
  图 2  放开电压的增幅 GV 对放开无功的增幅 GQ，画出文档 13 的分类界线，按类别用不同的颜色和符号
  图 3  直流 N-1 容量与交流最佳已知可行容量之比 A/C，按母线编号排列
  表    图里用到的全部数（CSV），图上颜色对比度不足的地方以表为准

不是候选的位置（完整问题没有通过验收或容量不为正）在图 1、3 里留空并在图注里列出；不参加分类的位置不进图 2，同样列出。
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"      # 默认调色板的前五个分类色，固定顺序；已用校验脚本检查
SERIES = (("A", C1, "s"), ("B", C2, "D"), ("CV", C3, "^"), ("CQ", C4, "v"), ("C", INK, "o"))      # C 是主角，用墨色实心圆
CLASS_STYLE = dict(voltage=(C1, "^"), reactive=(C2, "v"), common=(C3, "D"), joint=(C4, "s"), low=(INK2, "o"))
TXT = dict(
    zh=dict(series=dict(A="A 直流 N-1", B="B 放开电压和无功", CV="CV 放开电压", CQ="CQ 放开无功", C="C 完整交流规则"),
            cls=dict(voltage="电压主导", reactive="无功主导", common="共同影响", joint="联合放开才敏感", low="低敏感"),
            bus="接入母线（编号）", mw="可接入容量（MW）", t1="各母线的五个容量，负荷水平 {lv:.2f}", t2="放开电压与放开无功各自的容量增幅，负荷水平 {lv:.2f}",
            gv="GV：放开电压后的增幅（%）", gq="GQ：放开无功后的增幅（%）", t3="直流 N-1 容量与交流最佳已知可行容量之比，负荷水平 {lv:.2f}", ratio="A / C",
            note1="交流各项是最佳已知可行容量，不是已证明的最大值。未列出的母线不是候选：{x}", note2="界线按文档 13：5% 和 2 倍。只标出增幅达到 10% 的母线编号，其余见表。\n不参加分类的母线：{x}",
            note3="比值为 1 的横线表示两者相等。直流模型不是交流模型的松弛，比值可以小于 1。未列出的母线不是候选：{x}", none="无"),
    en=dict(series=dict(A="A  DC N-1", B="B  voltage and reactive limits relaxed", CV="CV  voltage limits relaxed", CQ="CQ  reactive limits relaxed", C="C  full AC rules"),
            cls=dict(voltage="voltage-dominated", reactive="reactive-dominated", common="both", joint="only when both relaxed", low="low sensitivity"),
            bus="Point of interconnection (bus index)", mw="Hosting capacity (MW)", t1="Five capacities at each bus, load level {lv:.2f}",
            t2="Capacity gain from relaxing voltage vs. reactive limits, load level {lv:.2f}", gv="GV: gain with voltage limits relaxed (%)",
            gq="GQ: gain with reactive limits relaxed (%)", t3="Ratio of DC N-1 capacity to best-known AC feasible capacity, load level {lv:.2f}", ratio="A / C",
            note1="AC values are best-known feasible capacities, not proven maxima. Buses not shown are not candidates: {x}",
            note2="Boundaries follow the registered rule: 5% and a factor of 2. Only buses with a gain of at least 10% are labelled; see the table for the rest.\nBuses not classified: {x}",
            note3="The line at 1 marks equality. The DC model is not a relaxation of the AC model, so the ratio can be below 1. Buses not shown are not candidates: {x}", none="none"))


def setup(lang):
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                         "axes.axisbelow": True, "figure.dpi": 200, "savefig.bbox": "tight", "axes.unicode_minus": False, "legend.frameon": False})
    if lang == "zh":
        have = {f.name for f in font_manager.fontManager.ttflist}
        for name in ("Noto Sans CJK SC", "Noto Sans CJK JP", "Source Han Sans SC", "SimHei", "Microsoft YaHei", "WenQuanYi Micro Hei", "PingFang SC"):
            if name in have:
                plt.rcParams["font.family"] = name
                return True
        return False
    plt.rcParams["font.family"] = "DejaVu Sans"
    return True


def save(fig, out, name, lang):
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}_{lang}.{ext}")
    plt.close(fig)


def fig1(rows, lv, t, out, lang):
    cand = [r for r in rows if r["candidate"]]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for r in cand:                                             # 每条母线一根细竖线，连起最小和最大的容量
        vals = [r[k] for k, _, _ in SERIES if r[k] is not None]
        ax.plot([r["bus"]] * 2, [min(vals), max(vals)], color=GRID, lw=1.2, zorder=1)
    for k, color, marker in SERIES:
        xs = [r["bus"] for r in cand if r[k] is not None]
        ax.scatter(xs, [r[k] for r in cand if r[k] is not None], s=34 if k == "C" else 26, color=color, marker=marker, edgecolors="white", linewidths=0.7,
                   label=t["series"][k], zorder=3 if k == "C" else 2)
    ax.set_xticks(range(39))
    ax.set_xlim(-0.8, 38.8)
    ax.set_ylim(bottom=0)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel(t["bus"])
    ax.set_ylabel(t["mw"])
    ax.set_title(t["t1"].format(lv=lv), loc="left", fontsize=11)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.16), handletextpad=0.3, columnspacing=1.2)
    miss = [str(r["bus"]) for r in rows if not r["candidate"]]
    fig.text(0.01, -0.12, t["note1"].format(x="、".join(miss) if miss and lang == "zh" else ", ".join(miss) or t["none"]), fontsize=8, color=INK2)
    save(fig, out, "fig1_capacities", lang)


def fig2(rows, lv, t, out, lang):
    pts = [r for r in rows if r["cls"]]
    fig, ax = plt.subplots(figsize=(5.6, 5.2))
    top = max([12.0] + [100 * max(r["GV"], r["GQ"]) for r in pts]) * 1.08
    ax.plot([5, 5], [0, top], color=INK2, lw=0.8, ls=(0, (4, 3)))             # GV = 5%
    ax.plot([0, top], [5, 5], color=INK2, lw=0.8, ls=(0, (4, 3)))             # GQ = 5%
    ax.plot([5, top], [2.5, top / 2], color=INK2, lw=0.8, ls=(0, (1, 2)))     # GV = 2 GQ
    ax.plot([2.5, top / 2], [5, top], color=INK2, lw=0.8, ls=(0, (1, 2)))     # GQ = 2 GV
    for cls, (color, marker) in CLASS_STYLE.items():
        sel = [r for r in pts if r["cls"] == cls]
        if sel:
            ax.scatter([100 * r["GV"] for r in sel], [100 * r["GQ"] for r in sel], s=42, color=color, marker=marker, edgecolors="white", linewidths=0.8, clip_on=False,
                       label=f"{t['cls'][cls]}（{len(sel)}）" if lang == "zh" else f"{t['cls'][cls]} ({len(sel)})", zorder=3)
    for r in pts:                                                             # 事后改动（文档 23 第 6.6 节）：靠近原点的编号互相重叠，只标增幅达到 10% 的，其余见表
        if max(r["GV"], r["GQ"]) >= 0.10:
            ax.annotate(str(r["bus"]), (100 * r["GV"], 100 * r["GQ"]), xytext=(4, 3), textcoords="offset points", fontsize=7, color=INK2)
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_aspect("equal")
    ax.set_xlabel(t["gv"])
    ax.set_ylabel(t["gq"])
    ax.set_title(t["t2"].format(lv=lv), loc="left", fontsize=11)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, handletextpad=0.2, columnspacing=1.0)
    miss = [str(r["bus"]) for r in rows if r["candidate"] and not r["cls"]]
    fig.text(0.01, -0.17, t["note2"].format(x=("、" if lang == "zh" else ", ").join(miss) or t["none"]), fontsize=8, color=INK2)
    save(fig, out, "fig2_classes", lang)


def fig3(rows, lv, t, out, lang):
    cand = [r for r in rows if r["candidate"] and r["A"] and r["A"] > 0]
    fig, ax = plt.subplots(figsize=(10, 3.4))
    ax.bar([r["bus"] for r in cand], [r["A"] / r["C"] for r in cand], width=0.62, color=C1)
    ax.axhline(1.0, color=INK, lw=0.9)
    ax.set_xticks(range(39))
    ax.set_xlim(-0.8, 38.8)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel(t["bus"])
    ax.set_ylabel(t["ratio"])
    ax.set_title(t["t3"].format(lv=lv), loc="left", fontsize=11)
    miss = [str(r["bus"]) for r in rows if r not in cand]
    fig.text(0.01, -0.08, t["note3"].format(x=("、" if lang == "zh" else ", ").join(miss) or t["none"]), fontsize=8, color=INK2)
    save(fig, out, "fig3_dc_ac_ratio", lang)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("summary")
    ap.add_argument("--level", type=float, default=0.90)
    ap.add_argument("--out", default="results/figures")
    a = ap.parse_args()
    summ = json.loads(Path(a.summary).read_text(encoding="utf-8"))
    rows = sorted(summ["levels"][str(round(a.level, 2))].values(), key=lambda r: r["bus"])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"table_L{a.level:.2f}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["bus", "A", "C", "CV", "CQ", "B", "GV", "GQ", "GB", "A_over_C", "candidate", "classifiable", "class"])
        for r in rows:
            w.writerow([r["bus"], r["A"], r["C"], r["CV"], r["CQ"], r["B"], r["GV"], r["GQ"], r["GB"],
                        r["A"] / r["C"] if r["candidate"] and r["C"] else "", r["candidate"], r["classifiable"], r["cls"] or ""])
    for lang in ("zh", "en"):
        if not setup(lang):
            print("没有找到可用的中文字体，中文版的图没有生成；请在装有中文字体的机器上运行。")
            continue
        for fn in (fig1, fig2, fig3):
            fn(rows, a.level, TXT[lang], out, lang)
    print(f"负荷水平 {a.level:.2f}：{len(rows)} 条母线。图和表在 {out}/")


if __name__ == "__main__":
    main()
