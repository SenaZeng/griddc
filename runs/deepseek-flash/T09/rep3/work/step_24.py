import pandas as pd, numpy as np, pandapower as pp
H=np.load('Hnum.npy')
gens=pd.read_csv('generators.csv'); net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values/Pmax_tot
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
def run(hh,pdc):
    net2=pp.from_json('network.json')
    net2.load['p_mw']=net2.load.p_mw*hh
    net2.load.loc[net2.load.bus==0,'p_mw']+=pdc
    S=hh*Ltot+pdc
    g10=gens.iloc[:10]; sg=gens.iloc[10:32]
    net2.gen['p_mw']=list(g10.p_max_mw*S/Pmax_tot)
    net2.sgen['p_mw']=list(sg.p_max_mw*S/Pmax_tot)
    net2.ext_grid['p_mw']=197.0*S/Pmax_tot
    pp.rundcpp(net2)
    fl=np.concatenate([net2.res_line.p_from_mw.values,net2.res_trafo.p_hv_mw.values])
    Pbus=alpha*S-hh*Lbus; Pbus[0]-=pdc
    return fl, H@Pbus
fl,fa=run(1.0,680.84955)
print(np.round(fl,2)); print(np.round(fa,2))
print('ratio',np.max(np.abs(fl)/lim.normal_mw.values), np.argmax(np.abs(fl)/lim.normal_mw.values))
print('ratio anal',np.max(np.abs(fa)/lim.normal_mw.values))
