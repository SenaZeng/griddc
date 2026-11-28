import os, json
print(os.listdir('.'))
print(open('task.json', encoding='utf-8').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
print(open('load_profile.csv').read())