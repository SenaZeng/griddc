import pandapower as pp, numpy as np, pandas as pd, copy
net=pp.from_json('network.json'); gen=pd.read_csv('generators.csv')
print('Ptot', gen.p_max_mw.sum(), 'Ltot', net.load.p_mw.sum())
Pdc=50.0
n2=copy.deepcopy(net)
row=dict(n2.load.iloc[0]); row.update({'bus':8,'p_mw':Pdc,'q_mvar':0.0})
n2.load=pd.concat([n2.load,pd.DataFrame([row])],ignore_index=True)
n2.gen['p_mw']=0.0; n2.sgen['in_service']=False
factor=(net.load.p_mw.sum()+Pdc)/gen.p_max_mw.sum()
print('factor',factor)
srow=dict(n2.sgen.iloc[0])
for _,r in gen.iterrows():
    row2=dict(srow); row2.update({'bus':int(r.bus),'p_mw':-r.p_max_mw*factor,'in_service':True,'q_mvar':0.0})
    n2.sgen=pd.concat([n2.sgen,pd.DataFrame([row2])],ignore_index=True)
print(n2.sgen.sgen.sum() if False else n2.sgen.p_mw.sum(), n2.sgen[n2.sgen.in_service].p_mw.sum(), n2.load.p_mw.sum())
print(n2.load.tail(3))
