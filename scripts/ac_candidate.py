"""对排在前面的候选母线做两项复核。

  1. 第二种求解办法（序列二次规划）从两个初值复核完整交流容量 C。
  2. 只放开电压限额（BV）、只放开无功限额（BQ）各算一次，分辨是哪一类约束在限制容量。
全部结果经独立校验器按相应规则确认。用法：python scripts/ac_candidate.py <母线索引> results/ac_screen
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from ac_screen import run_one   # noqa: E402

bus, out = int(sys.argv[1]), Path(sys.argv[2])
d = out / f"bus{bus:02d}"
task = d / "task"
res = dict(bus=bus)
res["C_sqp"] = [run_one(task, "C", None, s, method="sqp") for s in ("file", "flat")]
res["BV"] = [run_one(task, "BV", "v", s) for s in ("file", "flat")]
res["BQ"] = [run_one(task, "BQ", "q", s) for s in ("file", "flat")]
(d / "candidate.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
best = lambda rs: max((r["dc_mw"] for r in rs if r["ok"]), default=None)
print(json.dumps(dict(bus=bus, C_sqp=best(res["C_sqp"]), BV=best(res["BV"]), BQ=best(res["BQ"])), ensure_ascii=False))
