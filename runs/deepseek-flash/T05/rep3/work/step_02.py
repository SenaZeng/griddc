import os
for f in os.listdir('.'):
    print(f)
print(open('task.json').read())
print(open('generators.csv').read()[:2000])
print(open('limits.csv').read()[:4000])
print(open('load_profile.csv').read())