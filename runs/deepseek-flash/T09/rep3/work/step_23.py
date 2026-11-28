import pandas as pd, numpy as np, pandapower as pp
x=np.load('opt_sol.npy'); T=168
P=x[0]; d=x[1:1+T]; r=x[1+T:]
lp=pd.read_csv('load_profile.csv'); h=lp.h.values
gens=pd.read_csv('generators.csv'); net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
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
    return fl
worst=-1e9; wt=None
for t in range(T):
    fl=run(h[t],P-d[t]+r[t])
    ratio=np.max(np.abs(fl)/lim.normal_mw.values)
    if ratio>worst: worst=ratio; wt=t
print('worst ratio',worst,'hour idx',wt,'P',P)
# rigid check
Pr=680.84955
fl=run(1.0,Pr); print('rigid flow max ratio',np.max(np.abs(fl)/lim.normal_mw.values))
fl=run(1.0,680.9); print('rigid +0.05 ratio',np.max(np.abs(fl)/lim.normal_mw.values))
# check pdc nonneg and limits of d,r
print('pdc min',(P-d+r).min(),'d<=0.3P',d.max()<=0.3*P+1e-9,'r<=0.15P',r.max()<=0.15*P+1e-9)
