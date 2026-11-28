import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
nb=len(net.bus)
net.load['p_mw']=0.0
net.gen['p_mw']=0.0
net.sgen['p_mw']=0.0
net.shunt['p_mw']=0.0
# remove all sgen/gen to avoid issues? keep with 0
H=np.zeros((len(net.line)+len(net.trafo), nb))
inj=10.0
for b in range(nb):
    net.sgen['p_mw']=0.0
    # add temp sgen at bus b (must be in_service)
    idx = net.sgen.index[net.sgen.bus==b]
    if len(idx)>0:
        net.sgen.loc[idx[0],'p_mw']=inj
        temp=False
    else:
        net.sgen.loc[len(net.sgen),['bus','p_mw','q_mvar','in_service']]=[b,inj,0.0,True]
        temp=True
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_from_mw.values])
    H[:,b]=f/inj
    if temp: net.sgen.drop(net.sgen.index[-1],inplace=True)
np.save('H.npy',H)
print(np.round(H[:,:6],3))
print('colsum', H.sum(axis=0)[:5])
