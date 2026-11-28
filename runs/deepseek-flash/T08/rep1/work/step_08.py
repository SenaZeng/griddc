import pandapower as pp, numpy as np, pandas as pd, json, copy
net = pp.from_json('network.json')
nb = len(net.bus)
net.load['p_mw']=0.0; net.sgen['p_mw']=0.0
net.gen.drop(net.gen.index, inplace=True)
net.ext_grid['bus']=0
print(net.res_line.columns.tolist(), net.res_trafo.columns.tolist())
PTDF=np.zeros((len(net.line)+len(net.trafo), nb))
for i in range(nb):
    if i==0: continue
    n=copy.deepcopy(net)
    pp.create_sgen(n, bus=i, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(n)
    PTDF[:,i]=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
np.save('ptdf.npy',PTDF)
np.set_printoptions(precision=4, suppress=True, linewidth=250)
print(PTDF)
