import os
for f in os.listdir('.'):
    print(f)
print('---')
print(open('task.json').read())
print('---')
print(open('generators.csv').read())
print('---')
print(open('limits.csv').read())
print('---')
print(open('load_profile.csv').read())
