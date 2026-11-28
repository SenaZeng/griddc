import pandapower as pp, pandas as pd, numpy as np
net0 = pp.from_json('network.json')
nb=len(net0.bus)
Hs = dict(np.load('Hs.npz')); m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
h=0.9; Pc=157.3; L=h*load.sum()
p = gfrac*(L+Pc) - load*h; p[7]-=Pc
H=Hs['none']; f=H@p
n=net0.deepcopy()
n.load['p_mw']=n.load.p_mw*h; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
for b in range(nb): pp.create_sgen(n,b,p_mw=p[b])
pp.create_load(n,7,p_mw=Pc)
pp.rundcpp(n)
fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
print("ext_grid slack absorbed:", n.res_ext_grid.p_mw.values)
print("max abs diff:", np.abs(fa-f).max())
