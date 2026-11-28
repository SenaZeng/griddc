import pandapower as pp, pandas as pd, numpy as np, json, time

ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r'])
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv'); h=prof['h'].values
T=len(h); P=158.4; Pdc=P-d+r
assert len(d)==T and len(r)==T
load_bus=np.zeros(len(net.bus))
for _,row in net.load.iterrows():
    if row.in_service: load_bus[int(row.bus)]+=row.p_mw*row.scaling
Gtot=gens.p_max_mw.sum(); Lsum=load_bus.sum()
branches=[(b.split('_')[0],int(b.split('_')[1])) for b in lim.branch_id]
case_branch=[None]+[k for k in range(len(branches)) if k!=9]
gen_rows=gens[gens.gen_id.str.startswith('gen_')]; sgen_rows=gens[gens.gen_id.str.startswith('sgen_')]
gmax=gen_rows.p_max_mw.values; smax=sgen_rows.p_max_mw.values

net2=pp.from_json('network.json'); net2.load['scaling']=1.0
oi=net2.load.index.values; ob=net2.load.bus.values.astype(int)
dcl=pp.create_load(net2,bus=6,p_mw=P)
def flows(n):
    return np.array([n.res_line.at[idx,'p_from_mw'] if typ=='line' else n.res_trafo.at[idx,'p_hv_mw'] for typ,idx in branches])
t0=time.time(); maxviol=-1e9; worst=None
for t in range(T):
    W=h[t]*Lsum+Pdc[t]
    net2.load.loc[oi,'p_mw']=h[t]*load_bus[ob]
    net2.load.at[dcl,'p_mw']=Pdc[t]
    net2.gen['p_mw']=gmax*W/Gtot; net2.sgen['p_mw']=smax*W/Gtot
    for ci,k in enumerate(case_branch):
        if k is not None:
            typ,idx=branches[k]
            if typ=='line': net2.line.at[idx,'in_service']=False
            else: net2.trafo.at[idx,'in_service']=False
        pp.rundcpp(net2)
        f=flows(net2)
        L=lim.normal_mw.values if ci==0 else lim.emergency_mw.values
        mask=np.ones(len(branches),bool)
        if k is not None: mask[k]=False
        mv=((np.abs(f)-L)[mask]).max()
        if mv>maxviol: maxviol=mv; worst=(t+1,ci,k)
        if k is not None:
            typ,idx=branches[k]
            if typ=='line': net2.line.at[idx,'in_service']=True
            else: net2.trafo.at[idx,'in_service']=True
print('verify time',time.time()-t0,'max violation',maxviol,'worst',worst)
C=np.cumsum(d); R=np.cumsum(r)
ok = (d>=0).all() and (d<=0.3*P).all() and (r>=0).all() and (r<=0.15*P).all() \
     and (Pdc>=0).all() and (R<=C+1e-9).all() \
     and all(R[t]>=(C[t-6] if t>=6 else 0)-1e-9 for t in range(T)) and abs(C[-1]-R[-1])<1e-7
print('all flexibility rules ok:', ok, 'sum d =', d.sum())