import pandapower as pp
import pandas as pd
import numpy as np
import json

net = pp.from_json('network.json')
print(net)
print('buses', net.bus)
print('loads', net.load)
print('sgen', net.sgen)
print('gen', net.gen)
print('ext_grid', net.ext_grid)
print('line', net.line)
print('trafo', net.trafo)
print('loads at bus 22?', net.load[net.load.bus==22])
print('loads sum', net.load.p_mw.sum())

gens = pd.read_csv('generators.csv')
print(gens.head())
print(gens.describe())
limits = pd.read_csv('limits.csv')
print(limits.head())
print(limits.describe())
profile = pd.read_csv('load_profile.csv')
print(profile.head())
print(profile.shape)
task = json.load(open('task.json'))
print(task)
