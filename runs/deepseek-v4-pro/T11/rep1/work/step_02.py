import json, pandas as pd
print(open('task.json').read())
print('--- generators.csv ---')
print(open('generators.csv').read())
print('--- limits.csv ---')
print(open('limits.csv').read())
print('--- load_profile head ---')
print(open('load_profile.csv').read()[:1000])