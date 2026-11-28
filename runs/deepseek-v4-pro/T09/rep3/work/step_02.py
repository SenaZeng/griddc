import pandapower as pp
import pandas as pd
import numpy as np
import json

net = pp.from_json('network.json')
print(net)
print('buses', net.bus)
print('line', net.line)
print('trafo', net.trafo)
print('load', net.load)
print('gen', net.gen)
print('sgen', net.sgen)
print('ext_grid', net.ext_grid)
print('poly_cost', net.poly_cost)
print('---generators.csv---')
print(open('generators.csv').read())
print('---limits.csv---')
print(open('limits.csv').read())
print('---load_profile head---')
print(open('load_profile.csv').read()[:500])
print('---task.json---')
print(open('task.json').read())
