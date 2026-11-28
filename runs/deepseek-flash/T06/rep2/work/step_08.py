code='''
import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx
net = pp.from_json('network.json')
print(net.shunt[['bus','p_mw','q_mvar','in_service']])
print(net.sn_mva)
'''
exec(compile(code,'s','exec'))
