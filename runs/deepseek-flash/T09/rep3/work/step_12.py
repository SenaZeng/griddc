import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makePTDF import makePTDF
H=np.load('Hnum.npy')
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
h=1.0; P=50.0; S=h*Ltot+P
alpha=gens.groupby('bus').p_max_mw.sum()/Pmax_tot
alpha=alpha.reindex(range(24),fill_value=0.0).values
Pbus=S*alpha - net.load.p_mw.reindex(range(24),fill_value=0.0).values
Pbus[0]-=P
flows=H@Pbus
net2=pp.from_json('network.json')
net2.load.p_mw=net2.load.p_mw*h
net2.load.loc[net2.load.bus==0,'p_mw']+=P
g10=gens.iloc[:10]; sg=gens.iloc[10:32]
net2.gen['p_mw']=list(g10.p_max_mw*S/Pmax_tot)
net2.sgen['p_mw']=list(sg.p_max_mw*S/Pmax_tot)
net2.ext_grid['p_mw']=197.0*S/Pmax_tot
pp.rundcpp(net2)
print(net2.res_gen.p_mw.values)
print(net2.res_sgen.p_mw.values)
print(net2.res_ext_grid.p_mw.values)
print(net2.res_bus.p_mw.values)
# actual injections
inj=pd.Series(0.0,index=range(24))
for b,v in zip(net2.gen.bus, net2.res_gen.p_mw.values): inj[b]+=v
for b,v in zip(net2.sgen.bus, net2.res_sgen.p_mw.values): inj[b]+=v
for b,v in zip(net2.ext_grid.bus, net2.res_ext_grid.p_mw.values): inj[b]+=v
for b,v in zip(net2.load.bus, net2.res_load.p_mw.values): inj[b]-=v
print(inj.values, inj.sum())
fl2=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print(np.max(np.abs(H@inj.values-fl2)))
