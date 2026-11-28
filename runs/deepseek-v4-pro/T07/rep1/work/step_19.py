import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json'); orig_load=net.load.p_mw.copy(); P0=orig_load.sum()
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
# Exclude ext_grid, use gen+sgen max only; ext_grid as slack? But rule A sum only gen+sgen? Hmm ext_grid is still generator but not in rule? we'll model ext_grid output = total - fixed gen, no limit maybe. 
Pmax=gens[~gens.gen_id.str.startswith('ext_grid_')].p_max_mw.sum()
print('Pmax excl ext', Pmax)
def flows(h,D):
    net.load.p_mw=orig_load*h
    net.load.loc[net.load.bus==6,'p_mw']+=D
    total=P0*h+D
    alpha=total/Pmax
    # set gen+sgen excluding ext
    for _,r in gens.iterrows():
        if r.gen_id.startswith('ext_grid_'): continue
        p=r.p_max_mw*alpha
        if r.gen_id.startswith('gen_'):
            idx=int(r.gen_id.split('_')[1]); net.gen.loc[idx,'p_mw']=p
        else:
            idx=int(r.gen_id.split('_')[1]); net.sgen.loc[idx,'p_mw']=p
    pp.rundcpp(net,check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
sens=flows(0,1); L=limits.normal_mw.values
best=np.inf
for _,row in lp.iterrows():
    h=row.h; b=flows(h,0)
    d=np.inf
    for i in range(len(L)):
        s=sens[i]
        if s>1e-12: cand=(L[i]-b[i])/s
        elif s<-1e-12: cand=(-L[i]-b[i])/s
        else: continue
        d=min(d,cand)
    d=min(d,Pmax - h*P0) # capacity of gen+sgen
    best=min(best,d)
print('best excl ext', best)
