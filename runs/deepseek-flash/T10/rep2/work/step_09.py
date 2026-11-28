import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
nb=len(net.bus)
net.load['p_mw']=0.0
net.gen['p_mw']=0.0
net.sgen['p_mw']=0.0
net.shunt['p_mw']=0.0
H=np.zeros((len(net.line)+len(net.trafo), nb))
inj=10.0
base_sgen = net.sgen.copy()
for b in range(nb):
    net.sgen = base_sgen.copy()
    net.sgen['p_mw']=0.0
    idx = net.sgen.index[net.sgen.bus==b]
    if len(idx)>0:
        net.sgen.loc[idx[0],'p_mw']=inj
    else:
        net.sgen.loc[len(net.sgen),['bus','p_mw','q_mvar','in_service']]=[b,inj,0.0,True]
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    H[:,b]=f/inj
np.save('H.npy',H)
print(np.round(H[:6,:8],3))
print(np.round(H[33:,:],3))
# sanity: rerun with actual random injection and compare
rng=np.random.default_rng(0)
p=rng.normal(size=nb); p-=p.mean()
net.sgen=base_sgen.copy(); net.sgen['p_mw']=0.0
net.gen['p_mw']=0.0
for b in range(nb):
    net.sgen.loc[len(net.sgen),['bus','p_mw','q_mvar','in_service']]=[b,p[b],0.0,True]
pp.rundcpp(net)
f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('max err', np.abs(H@p-f).max())
