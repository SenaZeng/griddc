import pandas as pd, json
print(open('task.json').read())
for f in ['generators.csv','limits.csv','load_profile.csv']:
    print('==',f)
    print(open(f).read()[:3000])
