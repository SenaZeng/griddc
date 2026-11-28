import pandapower as pp, numpy as np, pandas as pd, pickle
net0 = pp.from_json('network.json')
nb = len(net0.bus)
# base: zero all loads, gens, sgens
def base_net():
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0
    net.gen['p_mw']=0.0
    net.sgen['p_mw']=0.0
    net.shunt['p_mw']=0.0
    return net
net = base_net()
pp.rundcpp(net)
f0 = net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()
print('f0', np.abs(f0[0]).max(), np.abs(f0[1]).max())
A=[]
for i in range(nb):
    net = base_net()
    # inject +1 MW at bus i using sgen
    net.sgen.loc[len(net.sgen)] = {'bus':i,'p_mw':1.0,'in_service':True}
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    A.append(f)
A=np.array(A).T   # (nbranch, nbus)
print(A.shape, np.abs(A).max())
pickle.dump({'A':A,'f0':np.concatenate(f0)}, open('ptdf.pkl','wb'))
