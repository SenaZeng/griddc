import pandas as pd, json
print(open('task.json').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
print(open('load_profile.csv').read())
import pandapower as pp
net = pp.from_json('network.json')
print(net)
print(net.bus)
print(net.load)
print(net.gen)
print(net.line)
print(net.trafo)
print(net.ext_grid)