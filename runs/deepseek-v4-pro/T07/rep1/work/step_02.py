import os, json
for f in ['task.json','generators.csv','limits.csv','load_profile.csv']:
    print('---', f)
    if f.endswith('.json'):
        print(open(f).read()[:2000])
    else:
        print(open(f).read()[:2000])
print(os.listdir('.'))