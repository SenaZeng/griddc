import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makePTDF import makePTDF
net=pp.from_json('network.json')
pp.runpp(net)
ppci=net._ppc
H=makePTDF(ppci['baseMVA'], ppci['bus'], ppci['branch'], slack=12)
print(H.shape)
gens=pd.read_csv('generators.csv')
Pmax_tot=gens.p_max_mw.sum(); print('Pmax_tot',Pmax_tot)
Ltot=net.load.p_mw.sum(); print('Ltot',Ltot)
h=1.0; P=50.0
S=h*Ltot+P
alpha=gens.groupby('bus').p_max_mw.sum()/Pmax_tot
alpha=alpha.reindex(range(len(net.bus)),fill_value=0.0).values
Pbus=S*alpha - net.load.p_mw.reindex(range(len(net.bus)),fill_value=0.0).values
Pbus[0]-=P
print('sum Pbus',Pbus.sum())
flows=H@Pbus
net2=pp.from_json('network.json')
net2.load.p_mw=net2.load.p_mw*h
net2.load.loc[net2.load.bus==0,'p_mw']+=P
g10=gens.iloc[:10]; sg=gens.iloc[10:32]
net2.gen['p_mw'] = list(g10.p_max_mw*S/Pmax_tot)
net2.sgen['p_mw'] = list(sg.p_max_mw*S/Pmax_tot)
net2.ext_grid['p_mw']=197.0*S/Pmax_tot
pp.rundcpp(net2)
fl2=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('maxdiff',np.max(np.abs(flows-fl2)))
for i in range(38):
    print(i, round(flows[i],4), round(fl2[i],4))
