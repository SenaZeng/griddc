import numpy as np, pandas as pd, pandapower as pp, copy
PTDF=np.load('ptdf.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv'); gens=pd.read_csv('generators.csv')
net0=pp.from_json('network.json')
nb=24;T=24
pmax=gens.groupby('bus').p_max_mw.sum().reindex(range(nb),fill_value=0.0).values; Ptot=gens.p_max_mw.sum()
L0=net0.load.groupby('bus').p_mw.sum().reindex(range(nb),fill_value=0.0).values; Ltot=L0.sum()
e22=np.zeros(nb); e22[22]=1
a=PTDF@(-L0+pmax*Ltot/Ptot); c=PTDF@(pmax/Ptot-e22)
L=lim.normal_mw.values; h=lp.h.values
x=np.load('flexx.npy'); P=x[0]; d=x[1:1+T]; r=x[1+T:]
def pp_flows(hh,D):
    n=copy.deepcopy(net0); n.load['p_mw']=n.load['p_mw']*hh
    n.gen.drop(n.gen.index,inplace=True); n.sgen.drop(n.sgen.index,inplace=True)
    S=hh*Ltot+D
    for b in range(nb):
        if pmax[b]>0: pp.create_sgen(n,bus=b,p_mw=pmax[b]*S/Ptot,q_mvar=0)
    if D!=0: pp.create_load(n,bus=22,p_mw=D,q_mvar=0)
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
print('flex verification')
worst=0
for t in range(T):
    D=P-d[t]+r[t]
    f=pp_flows(h[t],D)
    ratio=np.abs(f)/L
    worst=max(worst,ratio.max())
    if ratio.max()>0.99999: print(t+1,'D=%.3f'%D,'max ratio %.6f'%ratio.max(),'branch',lim.branch_id.values[ratio.argmax()])
print('worst ratio',worst)
print('total d',d.sum(),'total r',r.sum(),'D check min D/P',(P-d+r).min()/P)
# rigid
Pr=77.77687499999945
print('rigid verification P=',Pr)
w=0
for t in range(T):
    f=pp_flows(h[t],Pr)
    r2=(np.abs(f)/L).max(); w=max(w,r2)
    if r2>0.9999: print(t+1,'ratio %.6f'%r2, lim.branch_id.values[(np.abs(f)/L).argmax()], 'flow %.3f'%f[(np.abs(f)/L).argmax()],'lim',L[(np.abs(f)/L).argmax()])
print('rigid worst',w)
