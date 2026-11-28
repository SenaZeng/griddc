"""按冻结的选址结果生成 AC01：题目目录、参考解（key）、给被测模型的隔离副本。

用法：python scripts/ac_build_task.py <母线索引> results/ac_screen
参考解取该母线全部经独立校验的完整交流方案里容量最大的一份（逐次线性规划三个初值、序列二次规划两个初值）。
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench.ac_grade import write_key      # noqa: E402
from gdbench.ac_instance import write_ac_instance   # noqa: E402
from gdbench.prompts_ac import render_ac    # noqa: E402
import platform, subprocess                  # noqa: E402,E401
import numpy, pandapower, scipy              # noqa: E402,E401

bus, screen = int(sys.argv[1]), Path(sys.argv[2])
d = screen / f"bus{bus:02d}"
runs = [dict(r, method="slp") for r in json.loads((d / "screen.json").read_text(encoding="utf-8"))["C"]["runs"]]
cand = d / "candidate.json"
if cand.exists():
    runs += json.loads(cand.read_text(encoding="utf-8"))["C_sqp"]
ok = [r for r in runs if r["ok"]]
want = {("slp", "file"), ("slp", "flat"), ("slp", "random1"), ("sqp", "file"), ("sqp", "flat")}
got = {(r["method"], r["start"].replace(":", "")) for r in ok}
if got != want:
    raise SystemExit(f"预定的五份完整交流方案不齐，不能生成参考解。缺少：{sorted(want - got)}")
best = max(ok, key=lambda r: r["dc_mw"])
print("经校验的完整交流方案：", [(r["method"], r["start"], round(r["dc_mw"], 3)) for r in ok])
tdir = ROOT / "bench_out_ac" / "tasks" / "AC01"
if tdir.exists():
    shutil.rmtree(tdir)
task = write_ac_instance(tdir, bus)
(tdir / "prompt.md").write_text(render_ac(task), encoding="utf-8")
key = write_key(ROOT / "bench_out_ac" / "keys" / "AC01.json", tdir,
                dict(dc_mw=best["dc_mw"], plan=best["plan"], method=best["method"], start=best["start"]),
                notes=dict(all_verified_runs=[(r["method"], r["start"], r["dc_mw"]) for r in ok],
                           versions=dict(python=platform.python_version(), pandapower=pandapower.__version__, numpy=numpy.__version__, scipy=scipy.__version__),
                           git_commit=subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()))
sb = ROOT / "sandbox_ac" / "AC01"
if sb.exists():
    shutil.rmtree(sb)
sb.mkdir(parents=True)
for name in ("prompt.md", "network.json", "generators_ac.csv", "limits_ac.csv"):      # task_ac.json 不给模型：其中的数值题面里都有
    shutil.copy(tdir / name, sb)
text = (sb / "prompt.md").read_text(encoding="utf-8")
assert f"{best['dc_mw']:.1f}" not in text and "reference" not in text
print(f"AC01：母线 {bus}，冻结的参考容量 {best['dc_mw']:.3f} MW（{best['method']}，初值 {best['start']}）")
print(f"题目目录 {tdir}；参考解 bench_out_ac/keys/AC01.json；隔离副本 {sb}（{len(list(sb.iterdir()))} 个文件）")
