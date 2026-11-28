from pathlib import Path
for f in ['prompt.md','task.json','network.json','load_profile.csv','limits.csv','generators.csv']:
    print('===== ', f, ' =====')
    if f.endswith('.json'):
        txt=Path(f).read_text()
        print(txt[:4000])
    else:
        print(Path(f).read_text()[:4000])
    print()
