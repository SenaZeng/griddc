import json, pandas as pd
print(open('task.json', encoding='utf-8').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
import pandapower as pp
net = pp.from_json('network.json')
print(net)
print(net.load)
print(net.bus)
h = pd.read_csv('load_profile.csv')
print(h.head(), len(h))
print(h.describe())