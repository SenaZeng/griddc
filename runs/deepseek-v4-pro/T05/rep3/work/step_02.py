import json, pandas as pd, numpy as np
import pandapower as pp
from pandapower import rundcpp

net = pp.from_json('network.json')
print('net keys')
print(net)
print('bus', net.bus)
print('load', net.load)
print('gen', net.gen)
print('sgen', net.sgen if 'sgen' in net else 'no sgen')
print('line', net.line)
print('trafo', net.trafo)

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
print('\ngenerators.csv')
print(gens)
print('\nlimits.csv')
print(limits)
print('\nload_profile')
print(load_profile)
print('\ntask.json')
print(task)
