import pandapower as pp, numpy as np, pandas as pd, copy
net=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
Ltot=net.load.p_mw.sum(); Ptot=gen.p_max_mw.sum(); nb=len(net.bus)
bg=np.zeros(nb)
for _,r in net.load.iterrows(): bg[int(r.bus)]+=r.p_mw
def pp_run(Pdc):
    n2=copy.deepcopy(net)
    n2.gen['in_service']=False; n2.sgen['in_service']=False
    fac=(Ltot+Pdc)/Ptot
    netp=bg.copy()
    for _,r in gen.iterrows(): netp[int(r.bus)]-=r.p_max_mw*fac
    netp[8]+=Pdc
    row=dict(n2.load.iloc[0]); n2.load=n2.load.iloc[0:0]
    for bb in range(nb):
        r2=dict(row); r2.update({'bus':bb,'p_mw':float(netp[bb]),'q_mvar':0.0})
        n2.load=pd.concat([n2.load,pd.DataFrame([r2])],ignore_index=True)
    pp.rundcpp(n2)
    return n2
for Pdc in [0.0,246.23]:
    n2=pp_run(Pdc)
    F=np.concatenate([n2.res_line.p_from_mw.values,n2.res_trafo.p_hv_mw.values])
    print(Pdc,'slack',n2.res_ext_grid.p_mw.values,'line_9',F[9],'maxratio',np.max(np.abs(F)/lim.normal_mw.values))
    print(np.round(F,2))
