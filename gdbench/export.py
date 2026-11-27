"""导出给被测模型看的题目目录：每道题一个独立目录，只含题面和数据文件。

用法：python -m gdbench.export --src bench_out --out sandbox
      python -m gdbench.export --src bench_out --out sandbox_doc --style doc --only T04 T08 T12
--style doc 生成“工程文件”风格的题面（见 prompts_doc.py）：数据文件相同，规则改由规程和协议两份文件给出，不附 task.json。
沙盒里每次只挂载一道题的目录。keys、源代码、文档、其他题目的记录都不能放进去。
"""
import argparse
import json
import shutil
from pathlib import Path

from . import prompts_doc

PUBLIC = ("prompt.md", "network.json", "generators.csv", "limits.csv", "load_profile.csv", "task.json")
DATA = ("network.json", "generators.csv", "limits.csv", "load_profile.csv")
FORBIDDEN = ("truth", "fingerprint", "seed", "selfcheck", "reference_plan", "level", "variant", "kind")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="bench_out")
    ap.add_argument("--out", default="sandbox")
    ap.add_argument("--style", choices=["explicit", "doc"], default="explicit")
    ap.add_argument("--only", nargs="*", help="只导出这些题")
    a = ap.parse_args()
    out = Path(a.out)
    for tdir in sorted((Path(a.src) / "tasks").iterdir()):
        if a.only and tdir.name not in a.only:
            continue
        dst = out / tdir.name
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        if a.style == "doc":
            for name in DATA:
                shutil.copy(tdir / name, dst)
            task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
            for name, text in prompts_doc.render_doc(task).items():
                (dst / name).write_text(text, encoding="utf-8")
        else:
            for name in PUBLIC:
                shutil.copy(tdir / name, dst)
        text = "".join(p.read_text(encoding="utf-8") for p in dst.iterdir() if p.suffix == ".md" or p.name == "task.json")
        leaked = [w for w in FORBIDDEN if w in text]
        if leaked:
            raise SystemExit(f"{tdir.name} 的公开文件里出现了不应公开的字段：{leaked}")
        print(f"{tdir.name}: {len(list(dst.iterdir()))} 个文件 -> {dst}")


if __name__ == "__main__":
    main()
