import pandapower as pp, numpy as np, pandas as pd, json
from pandapower.pypower import makeBdc
pd.set_option('display.width',250)
net = pp.from_json('network.json')
ppc, ppci = pp.pd2ppc(net, calculate_voltage_angles=False)
print(ppc.keys())
print(ppc['bus'].shape, ppc['branch'].shape)
print(ppc['bus'][:3])
print(ppc['branch'][:3])
print(ppc['internal']['Ybus'] if 'internal' in ppc else '')
print(type(ppci))
