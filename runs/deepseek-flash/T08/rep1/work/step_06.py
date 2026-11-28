import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
nb = len(net.bus)
# zero everything
net.load['p_mw']=0.0; net.sgen['p_mw']=0.0; net.gen['p_mw']=0.0
for i in net.ext_grid.index:
    pass
slack=0
net.ext_grid['bus']=slack
# check in service
print(net.ext_grid[['bus','in_service']])
print(net.bus[['in_service']].sum())
import copy
PTDF=np.zeros((len(net.line)+len(net.trafo), nb))
for i in range(nb):
    if i==slack: continue
    n=copy.deepcopy(net)
    pp.create_sgen(n, bus=i, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(n)
    PTDF[:,i]=np.concatenate([n.res_line.p_mw.values, n.res_trafo.p_mw.values])
print(PTDF.shape)
np.save('ptdf.npy',PTDF)
print(PTDF[:,:5])
