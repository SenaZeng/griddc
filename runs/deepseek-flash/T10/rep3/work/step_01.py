from pathlib import Path
print(Path('.').resolve())
for p in sorted(Path('.').iterdir()):
    print(p, p.stat().st_size)
print(Path('prompt.md').read_text())