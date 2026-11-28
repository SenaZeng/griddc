import numpy as np, pandas as pd, pandapower as pp, json
sol=np.load('sol.npy'); ng=33; d=sol[ng]
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
net0=pp.from_json('network.json')
net=pp.from_json('network.json')
net.gen.p_mw=sol[:10].copy()
net.sgen.p_mw=sol[10:32].copy()
pp.create_load(net,bus=1,p_mw=d)
pp.rundcpp(net)
fl=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('balance', sol[:32].sum()+sol[32], 'vs load+d', net.load.p_mw.sum())
print('base max ratio', np.max(np.abs(fl)/lim.normal_mw.values))
worst=0
for k in range(38):
    if k==9: continue
    n2=pp.from_json('network.json')
    n2.gen.p_mw=sol[:10].copy(); n2.sgen.p_mw=sol[10:32].copy()
    pp.create_load(n2,bus=1,p_mw=d)
    if k<33: n2.line.at[n2.line.index[k],'in_service']=False
    else: n2.trafo.at[n2.trafo.index[k-33],'in_service']=False
    pp.rundcpp(n2)
    fl2=np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])
    idxs=[i for i in range(38) if i!=k]
    ratio=np.max(np.abs(fl2[idxs])/lim.emergency_mw.values[idxs])
    worst=max(worst,ratio)
    if ratio>0.999: print('cont',lim.branch_id[k],'ratio',ratio)
print('worst contingency ratio', worst)
print('data center', d)
