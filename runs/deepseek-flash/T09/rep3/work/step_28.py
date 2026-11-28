import pandas as pd, numpy as np, pandapower as pp
gens=pd.read_csv('generators.csv'); net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum(); h=lp.h.values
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
    return np.concatenate([net2.res_line.p_from_mw.values,net2.res_trafo.p_hv_mw.values])
rat=lim.normal_mw.values
for P in [372.29557623638266,372.4]:
    for t in [148,41]:
        fl=run(h[t],P); r=np.abs(fl)/rat
        print(P,t,h[t],'maxratio',r.max(),lim.branch_id.values[r.argmax()],round(fl[r.argmax()],2),lim.normal_mw.values[r.argmax()])
