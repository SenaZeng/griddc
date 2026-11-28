"""对已经算完的筛选结果做补充校验，不重新求解。

第一版筛选程序没有让对照 B 经过独立校验器，也没有逐次记录成功与失败。本程序读入各母线已保存的方案，
用更新后的校验器重新确认：C 按完整规则，B 按放开电压和无功的规则；然后按统一格式重写 screen.json。
用法：python scripts/ac_recheck.py results/ac_screen
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench.ac_verifier import ACVerifier   # noqa: E402

STARTS = dict(C=("file", "flat", "random1"), B=("file", "flat"))
for d in sorted(Path(sys.argv[1]).glob("bus*")):
    old = d / "screen.json"
    if not old.exists():
        continue
    o = json.loads(old.read_text(encoding="utf-8"))
    if o.get("version") == 2:
        continue
    v = ACVerifier(d / "task")
    res = dict(bus=o["bus"], version=2, rechecked=True, A_dc_mw=o["A_dc_mw"])
    for label, starts in STARTS.items():
        runs = []
        for s in starts:
            f = d / f"{label}_{s}.json"
            r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            if not r:
                status = "no_output"
            elif not r.get("found"):
                status = "not_found"
            else:
                status = v.verify(r["plan"], mode="full" if label == "C" else "relaxed_vq")["status"]
            runs.append(dict(start=s, method="slp", status=status, ok=status == "feasible", dc_mw=r.get("dc_mw"), seconds=r.get("seconds"),
                             plan=r.get("plan"), binding=r.get("binding", [])[:8]))
        res[label] = dict(runs=runs)
    (d / "screen_v1.json").write_text(old.read_text(encoding="utf-8"), encoding="utf-8")     # 保留原始记录
    old.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"母线 {o['bus']:2d}：C " + " ".join(r["status"] for r in res["C"]["runs"]) + "；B " + " ".join(r["status"] for r in res["B"]["runs"]))
