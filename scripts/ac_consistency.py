"""一致性检查：每条母线最好的完整交流方案，按放宽规则也必须合规（完整规则的可行域包含在放宽规则的可行域里）。
同时列出放宽规则的容量小于完整规则容量的母线，这些是参考解程序没有算好的地方。
用法：python scripts/ac_consistency.py results/ac_screen"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench.ac_verifier import ACVerifier   # noqa: E402

bad, worse = [], []
for d in sorted(Path(sys.argv[1]).glob("bus*")):
    rec = json.loads((d / "screen.json").read_text(encoding="utf-8"))
    c = max((r for r in rec["C"]["runs"] if r["ok"]), key=lambda r: r["dc_mw"], default=None)
    b = max((r["dc_mw"] for r in rec["B"]["runs"] if r["ok"]), default=None)
    if c is None:
        continue
    v = ACVerifier(d / "task")
    st = {m: v.verify(c["plan"], mode=m)["status"] for m in ("relaxed_vq", "relaxed_v", "relaxed_q")}
    if set(st.values()) != {"feasible"}:
        bad.append((rec["bus"], st))
    if b is not None and b < c["dc_mw"]:
        worse.append((rec["bus"], round(b, 1), round(c["dc_mw"], 1)))
print("完整规则下合规、放宽规则下却不合规的母线（应当为空）：", bad)
print("放宽规则的容量小于完整规则容量的母线（参考解程序在这些母线上没有算好）：", worse)
