import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',200); pd.set_option('display.max_columns',50)
net = pp.from_json('network.json')
print(net.line)
print(net.trafo)
print(net.shunt)
print(net.bus_geodata if False else '')
lim = pd.read_csv('limits.csv')
print(lim)
