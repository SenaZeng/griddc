import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
print(net.res_line.columns.tolist())
print(net.load[['bus','p_mw']].T)
print('load sum', net.load.p_mw.sum())
# check bus-level load aggregation
L = net.load.groupby('bus').p_mw.sum()
print(L)
# rule A dispatch with P_dc = 0
Pmax_tot = gens.p_max_mw.sum()
Ltot = net.load.p_mw.sum()
print('Pmax_tot', Pmax_tot, 'Ltot', Ltot)
