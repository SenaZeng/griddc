import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
nb=24
Hn=np.zeros((38,nb))
for i in range(nb):
    net2=pp.from_json('network.json')
    net2.load['p_mw']=0.0
    net2.load['in_service']=False
    net2.sgen['p_mw']=0.0; net2.sgen['in_service']=False
    net2.gen['p_mw']=0.0
    # place 1MW injection at bus i and withdraw 1MW at bus 12
    # add sgen/load
    pp.create_sgen(net2,bus=i,p_mw=1.0)
    pp.create_load(net2,bus=12,p_mw=1.0)
    pp.rundcpp(net2)
    Hn[:,i]=np.concatenate([net2.res_line.p_from_mw.values,net2.res_trafo.p_hv_mw.values])
np.save('Hnum.npy',Hn)
print(Hn[:,0])
print(Hn[:,12])
print(Hn.sum(axis=1)[:10])
