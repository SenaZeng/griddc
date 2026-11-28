import json, pandas as pd, numpy as np
print(open('task.json').read())
print('--- generators.csv ---')
print(open('generators.csv').read())
print('--- limits.csv head ---')
print(open('limits.csv').read()[:2000])
print('--- load_profile head ---')
print(open('load_profile.csv').read()[:1000])