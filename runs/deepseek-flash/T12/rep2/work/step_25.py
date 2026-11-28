import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json'); nb=len(net0.bus)
m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
normal=lim.normal_mw.values; emerg=lim.emergency_mw.values
def maxratio(h,Pc):
    L=h*load.sum(); worst=0; where=None
    for c in [None]+[('line',k) for k in range(33) if k!=9]+[('trafo',k) for k in range(5)]:
        n=net0.deepcopy()
        lmv=normal
        if c:
            if c[0]=='line': n.line.at[c[1],'in_service']=False
            else: n.trafo.at[c[1],'in_service']=False
            idx=lim.index[lim.branch_id==f"{c[0]}_{c[1]}"][0]; lmv=emerg.copy(); lmv[idx]=np.inf
        n.load['p_mw']=n.load.p_mw*h; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
        for bb in range(nb): pp.create_sgen(n,bb,p_mw=gfrac[bb]*(L+Pc))
        pp.create_load(n,7,p_mw=Pc); pp.rundcpp(n)
        fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
        rat=(np.abs(fa)/lmv).max()
        if rat>worst: worst=rat; where=(c,int(np.argmax(np.abs(fa)/lmv)))
    return worst, where
b=np.load('bounds.npz'); highs=b['highs']
for hour in [42,48,60]:
    ti=hour-1; h=lp.h.values[ti]; hi=highs[ti]
    print(hour,"LP hi",round(hi,4), "ratio@hi",maxratio(h,hi), "ratio@hi+1",maxratio(h,hi+1), "ratio@hi-1", maxratio(h,hi-1))
