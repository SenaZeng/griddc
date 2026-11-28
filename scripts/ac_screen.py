"""对一条候选接入母线算三个容量并存档。

  A：直流模型 N-1（线性规划，精确）
  B：交流 N-1，放开母线电压和机组无功的运行限额（多个初值取最好，逐个经独立校验器按放宽规则确认）
  C：完整交流 N-1（多个初值取最好，逐个经独立校验器按完整规则确认）

用法：python scripts/ac_screen.py <母线索引> <输出目录>
B、C 都是非凸问题，给出的是"目前找到的最好解"，不是全局最优。
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench.ac_dc_capacity import dc_n1_capacity   # noqa: E402
from gdbench.ac_instance import write_ac_instance   # noqa: E402

PLAN = dict(C=(None, ("file", "flat", "random:1")), B=("vq", ("file", "flat")))


def run_one(task, label, relax, start, method="slp"):
    tag = f"{label}_{start.replace(':', '')}" + ("" if method == "slp" else f"_{method}")
    f, lg = task.parent / f"{tag}.json", task.parent / f"{tag}.log"
    if f.exists():
        f.unlink()
    cmd = [sys.executable, str(ROOT / "scripts" / "ac_reference.py"), str(task), "--mode", "max", "--start", start, "--method", method, "--out", str(f)]
    cmd += ["--relax", relax] if relax else []
    with open(lg, "w") as log:
        rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
    r = json.loads(f.read_text(encoding="utf-8")) if (rc == 0 and f.exists()) else {}
    status = "crashed" if rc != 0 else ("no_output" if not r else ("not_found" if not r.get("found") else r["verifier"]["status"]))
    return dict(start=start, method=method, returncode=rc, status=status, ok=status == "feasible", dc_mw=r.get("dc_mw"), seconds=r.get("seconds"),
                plan=r.get("plan"), binding=r.get("binding", [])[:8])


if __name__ == "__main__":
    bus, out = int(sys.argv[1]), Path(sys.argv[2])
    d = out / f"bus{bus:02d}"
    write_ac_instance(d / "task", bus)
    res = dict(bus=bus, version=2, A_dc_mw=dc_n1_capacity(d / "task"))
    for label, (relax, starts) in PLAN.items():
        res[label] = dict(runs=[run_one(d / "task", label, relax, s) for s in starts])
    (d / "screen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    from gdbench.ac_gate import evaluate
    e = evaluate(res)
    print(json.dumps({k: e[k] for k in ("bus", "A", "B", "C", "drop", "spread", "passed")}, ensure_ascii=False))
