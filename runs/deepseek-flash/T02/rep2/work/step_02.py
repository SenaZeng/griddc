import os
print(os.listdir('.'))
for f in ['generators.csv','limits.csv','load_profile.csv','task.json']:
    print('---',f)
    print(open(f).read())
