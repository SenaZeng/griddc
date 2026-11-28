import pandapower as pp, numpy as np, pandas as pd
H=np.load('Hnum.npy')
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
def check(h,P):
    S=h*Ltot+P
    Pbus=S*alpha - Lbus; Pbus[0]-=P
    net2=pp.from_json('network.json')
    net2.load['p_mw']=net2.load.p_mw*h
    net2.load.loc[net2.load.bus==0,'p_mw']+=P
    g10=gens.iloc[:10]; sg=gens.iloc[10:32]
    net2.gen['p_mw']=list(g10.p_max_mw*S/Pmax_tot)
    net2.sgen['p_mw']=list(sg.p_max_mw*S/Pmax_tot)
    net2.ext_grid['p_mw']=197.0*S/Pmax_tot
    pp.rundcpp(net2)
    fl2=np.concatenate([net2.res_line.p_from_mw.values,net2.res_trafo.p_hv_mw.values])
    return np.max(np.abs(H@Pbus-fl2))
print(check(1.0,50.0), check(0.55,700.0))
