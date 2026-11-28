import pandapower as pp
import numpy as np
import pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')

# Build PTDF matrix for DC power flow.
# We can use pp.makePTDF? Let's check net has ext_grid at bus 12, and in DC slack.
print('net ext_grid', net.ext_grid)
print('net.bus index', net.bus.index.tolist())
print('net.gen', net.gen[['bus','p_mw']].to_string())
print('net.sgen', net.sgen[['bus','p_mw']].to_string())
print('net.load bus/p', net.load[['bus','p_mw']].to_string())
print('line from_to', net.line[['from_bus','to_bus']].head(20).to_string())
print('trafo from_to', net.trafo[['hv_bus','lv_bus']].to_string())
