import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json'); nb=len(net0.bus)
Hs=dict(np.load('Hs.npz')); m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
s=np.load('sched.npz'); d=s['d']; r=s['r']; P=157.3
def inj(h,Pc):
    L=h*load.sum(); p=gfrac*(L+Pc)-load*h; p[7]-=Pc; return p
normal=lim.normal_mw.values; emerg=lim.emergency_mw.values
worst=0; wh=None
for t in range(len(lp)):
    Pc=P-d[t]+r[t]; h=lp.h.values[t]; p=inj(h,Pc)
    f=Hs['none']@p
    rat=np.abs(f)/normal
    if rat.max()>worst: worst=rat.max(); wh=(t+1,'none',rat.argmax(),f[rat.argmax()],normal[rat.argmax()])
    for k in range(38):
        bid=lim.branch_id[k]
        if bid not in Hs: continue
        fc=Hs[bid]@p
        em=emerg.copy(); em[k]=np.inf
        rat=np.abs(fc)/em
        if rat.max()>worst: worst=rat.max(); wh=(t+1,bid,rat.argmax(),fc[rat.argmax()],em[rat.argmax()])
print("max ratio (H-based, all hours/states):",worst, wh)

# spot-check with real pandapower
gen=pd.read_csv('generators.csv')
hours=[42,43,60,100,120,150]
maxdiff=0; maxrat=0
for t in hours:
    ti=t-1; h=lp.h.values[ti]; Pc=P-d[ti]+r[ti]; L=h*load.sum()
    for c in [None]+[('line',k) for k in range(33) if k!=9]+[('trafo',k) for k in range(5)]:
        n=net0.deepcopy()
        if c: 
            if c[0]=='line': n.line.at[c[1],'in_service']=False
            else: n.trafo.at[c[1],'in_service']=False
        n.load['p_mw']=n.load.p_mw*h; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
        for bb in range(nb): pp.create_sgen(n,bb,p_mw=gfrac[bb]*(L+Pc))
        pp.create_load(n,7,p_mw=Pc); pp.rundcpp(n)
        fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
        key='none' if c is None else f"{c[0]}_{c[1]}"
        fh=Hs[key]@inj(h,Pc)
        maxdiff=max(maxdiff,np.abs(fa-fh).max())
        lmv = normal if c is None else emerg
        if c is not None:
            idx=lim.index[lim.branch_id==f"{c[0]}_{c[1]}"][0]; lmv=emerg.copy(); lmv[idx]=np.inf
        maxrat=max(maxrat,(np.abs(fa)/lmv).max())
print("pandapower vs H maxdiff:",maxdiff, " max ratio:",maxrat)
