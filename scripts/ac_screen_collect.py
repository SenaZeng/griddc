"""汇总各母线的三个容量对照，并按冻结的规则（gdbench/ac_gate.py）排序。
用法：python scripts/ac_screen_collect.py results/ac_screen"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gdbench.ac_gate import rank   # noqa: E402

recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(sys.argv[1]).glob("bus*/screen.json"))]
old = [r["bus"] for r in recs if r.get("version") != 2]
if old:
    raise SystemExit(f"这些母线的记录还是第一版格式，请先运行 scripts/ac_recheck.py：{old}")
ranked, ev = rank(recs)
f = lambda x, w, k=1: f"{x:>{w}.{k}f}" if isinstance(x, (int, float)) else f"{'—':>{w}}"
print(f"{'母线':>4} {'A 直流':>8} {'B':>8} {'C':>8} {'降幅%':>7} {'C 差%':>6} {'C 成功':>6} {'B 成功':>6}  门禁1234  贴边的电压或无功约束")
for e in ev:
    g = "".join("✓" if x else "×" for x in e["gates"].values())
    print(f"{e['bus']:>4} {f(e['A'], 8)} {f(e['B'], 8)} {f(e['C'], 8)} {f(None if e['drop'] is None else 100 * e['drop'], 7, 2)} "
          f"{f(None if e['spread'] is None else 100 * e['spread'], 6, 2)} {e['c_feasible']}/{e['c_planned']:<4} {e['b_feasible']}/{e['b_planned']:<4}  {g:8s}  {'; '.join(e['vq_binding'][:3]) or '（无）'}")
print(f"\n共 {len(ev)} 条母线，通过四道门禁 {len(ranked)} 条。按降幅排序：")
for i, e in enumerate(ranked, 1):
    print(f"  {i:2d}. 母线 {e['bus']:2d}  降幅 {100 * e['drop']:.2f}%  C = {e['C']:.1f} MW  B = {e['B']:.1f} MW  A = {e['A']:.1f} MW")
(Path(sys.argv[1]) / "ranking.json").write_text(json.dumps(dict(ranked=[e["bus"] for e in ranked], all=ev), ensure_ascii=False, indent=1), encoding="utf-8")
