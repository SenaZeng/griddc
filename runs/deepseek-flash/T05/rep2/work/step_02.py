import os
for f in os.listdir('.'):
    print(f)
print(open('task.json').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
print(open('load_profile.csv').read())
