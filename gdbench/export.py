"""导出给被测模型看的题目目录：每道题一个独立目录，只含题面和数据文件。

用法：python -m gdbench.export --src bench_out --out sandbox
沙盒里每次只挂载一道题的目录。keys、源代码、文档、其他题目的记录都不能放进去。
"""
import argparse
import shutil
from pathlib import Path

PUBLIC = ("prompt.md", "network.json", "generators.csv", "limits.csv", "load_profile.csv", "task.json")
FORBIDDEN = ("truth", "fingerprint", "seed", "selfcheck", "reference_plan", "level", "variant", "kind")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="bench_out")
    ap.add_argument("--out", default="sandbox")
    a = ap.parse_args()
    out = Path(a.out)
    for tdir in sorted((Path(a.src) / "tasks").iterdir()):
        dst = out / tdir.name
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        for name in PUBLIC:
            shutil.copy(tdir / name, dst)
        text = (dst / "task.json").read_text(encoding="utf-8") + (dst / "prompt.md").read_text(encoding="utf-8")
        leaked = [w for w in FORBIDDEN if w in text]
        if leaked:
            raise SystemExit(f"{tdir.name} 的公开文件里出现了不应公开的字段：{leaked}")
        print(f"{tdir.name}: {len(PUBLIC)} 个文件 -> {dst}")


if __name__ == "__main__":
    main()
