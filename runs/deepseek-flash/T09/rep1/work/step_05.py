import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
print(net.shunt.T)
# build clean net
import copy
n=copy.deepcopy(net)
n.load['p_mw']=0.0; n.load['q_mvar']=0.0
n.sgen['p_mw']=0.0; n.sgen['q_mvar']=0.0
n.gen['p_mw']=0.0
n.shunt['p_mw']=0.0; n.shunt['q_mvar']=0.0
n.ext_grid['vm_pu']=1.0
pp.rundcpp(n)
print(n.res_bus)
nb=len(n.bus)
# add sgen injection per bus
sgs=[]
for b in range(nb):
    idx=pp.create_sgen(n,bus=b,p_mw=0.0,q_mvar=0)
    sgs.append(idx)
H=[]
for b in range(nb):
    n.sgen.loc[sgs,'p_mw']=0.0
    n.sgen.at[sgs[b],'p_mw']=1.0
    pp.rundcpp(n)
    fl=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    H.append(fl)
H=np.array(H).T  # branch x bus
print(H.shape)
np.save('H.npy',H)
print(np.abs(H).max(), H[0,:5])