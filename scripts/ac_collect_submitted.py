"""把 AC01 上各模型留下的完整答案收集成一个文件，供两套校验器的比对测试使用。

用法： python scripts/ac_collect_submitted.py [runs_ac]
输出： bench_out_ac/keys/ac01_submitted_plans.json（该目录不被 git 跟踪；这些是答案材料，不进版本库）
只读取每次运行工作目录里的 answer.json，不执行任何模型写的程序。
"""
import json
import sys
from pathlib import Path

runs = Path(sys.argv[1] if len(sys.argv) > 1 else "runs_ac")
short = {"qwen-max": "qwen", "deepseek-flash": "flash", "deepseek-v4-pro": "pro"}
out = {}
for f in sorted(runs.glob("*/AC01/rep*/work/answer.json")):
    if f.is_symlink() or not f.is_file() or f.stat().st_size > 1_000_000:
        continue
    label, rep = f.parts[-5], f.parts[-3]
    try:
        out[f"{short.get(label, label)}_{rep}"] = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"跳过 {f}：{e}")
dst = Path("bench_out_ac/keys/ac01_submitted_plans.json")
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
print(f"收集到 {len(out)} 份答案：{sorted(out)} -> {dst}")
