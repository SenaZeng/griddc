import pandapower as pp, numpy as np, pandas as pd, json, copy

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')

buses = list(net.bus.index); nb=len(buses)
bidx = {b:i for i,b in enumerate(buses)}
nl = len(net.line); nt = len(net.trafo)
H = np.zeros((nl+nt, nb))
for i,b in enumerate(buses):
    n = copy.deepcopy(net)
    n.load['p_mw']=0.0; n.load['q_mvar']=0.0
    n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.sgen['q_mvar']=0.0
    n.load.loc[len(n.load)] = dict(name=None,bus=b,p_mw=1.0,q_mvar=0.0,const_z_percent=0,const_i_percent=0,scaling=1.0,in_service=True,type=None,controllable=False)
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    H[:, i] = -f
np.save('H.npy', H)
# load vector
load_bus = np.zeros(nb)
for _,r in net.load.iterrows():
    load_bus[bidx[r.bus]] += r.p_mw
print('total load', load_bus.sum())
print('sum H cols (should ~0):', H.sum(axis=1)[:5])
print(H[:,bidx[8]])
