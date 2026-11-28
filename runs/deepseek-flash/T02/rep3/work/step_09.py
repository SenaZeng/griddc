import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
x = np.load('x.npy'); ng=len(gens); dc=x[-1]
# assign
net.gen['p_mw'] = x[:10]
net.sgen['p_mw'] = x[10:32]
net.ext_grid['p_mw'] = x[32]
# loads background
orig = pp.from_json('network.json')
net.load['p_mw'] = orig.load['p_mw'].values
# add dc load at bus 8
idx = pp.create_load(net, 8, p_mw=dc)
pp.rundcpp(net)
fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('sum gen', x[:ng].sum(), 'load+dc', orig.load.p_mw.sum()+dc)
print('ext grid result', net.res_ext_grid.p_mw.values)
print('bus 8 balance', net.res_bus.loc[8].values)
print('max ratio', np.max(np.abs(fl)/lim.normal_mw.values))
print('worst', lim.branch_id[np.argmax(np.abs(fl)/lim.normal_mw.values)], fl[np.argmax(np.abs(fl)/lim.normal_mw.values)])
# check my linear model flows
A=np.load('A.npy')
loads = orig.load.groupby('bus').p_mw.sum().reindex(range(len(net.bus)),fill_value=0.0).values
G=np.zeros((24,ng))
for k,b in enumerate(gens.bus.values): G[b,k]=1
P = A@(G@x[:ng] - loads - dc*(np.arange(24)==8))
print('max diff linear vs pp', np.max(np.abs(P-fl)))