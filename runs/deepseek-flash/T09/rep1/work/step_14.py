import pandapower as pp, pandas as pd, numpy as np, copy
net=pp.from_json('network.json')
g=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values; T=len(h)
nb=len(net.bus)
load_b=np.zeros(nb)
for _,r in net.load.iterrows(): load_b[int(r.bus)]+=r.p_mw
L=load_b.sum()
G=np.zeros(nb)
for _,r in g.iterrows(): G[int(r.bus)]+=r.p_max_mw
Ptot=G.sum(); G=G/Ptot
n=copy.deepcopy(net)
n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
n.shunt['p_mw']=0.0
loads=[pp.create_load(n,bus=b,p_mw=0,q_mvar=0) for b in range(nb)]
sgens=[pp.create_sgen(n,bus=b,p_mw=0,q_mvar=0) for b in range(nb)]
def flows(Pdc_vec):
    out=[]
    for t in range(T):
        p=Pdc_vec[t]
        tot=h[t]*L+p
        n.load.loc[loads,'p_mw']=h[t]*load_b
        n.load.at[loads[0],'p_mw']+=p
        n.sgen.loc[sgens,'p_mw']=G*tot
        pp.rundcpp(n)
        out.append(np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values]))
    return np.array(out)
x=np.load('flex_fixed.npy'); P=x[0]; d=x[1:1+T]; r=x[1+T:]
Pvec=P-d+r
fl=flows(Pvec)
ratio=np.abs(fl)/F
print("FLEX max ratio", ratio.max(), "at", np.unravel_index(ratio.argmax(),ratio.shape), lim.branch_id[np.unravel_index(ratio.argmax(),ratio.shape)[1]])
print("P flex",P," min Pdc",Pvec.min())
# rigid check
Prig=372.29557623638283
fl2=flows(np.full(T,Prig)); rr=np.abs(fl2)/F
print("RIGID max ratio", rr.max(), lim.branch_id[np.unravel_index(rr.argmax(),rr.shape)[1]], np.unravel_index(rr.argmax(),rr.shape)[0])
# also slightly above rigid to confirm violation
fl3=flows(np.full(T,Prig+1.0)); print("RIGID+1 max ratio", (np.abs(fl3)/F).max())
# flex: try P flex + 0.5 with same d,r -> should violate
fl4=flows(Prig*0+ (P+0.5)-d+r); print("FLEX+0.5 max ratio",(np.abs(fl4)/F).max())