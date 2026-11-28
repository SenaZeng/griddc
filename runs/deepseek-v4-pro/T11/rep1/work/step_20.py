import pandapower as pp
import pandas as pd, numpy as np, copy, time
from scipy.optimize import linprog

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
orig_load=net0.load.p_mw.values.copy()
P=158.4; T=168; D=6
# Exclude ext_grid from rule A denominator and generation; keep ext_grid p=0 slack
gen_rows=gen_df[~gen_df.gen_id.str.startswith('ext_grid')].copy()
total_pmax_alt=gen_rows.p_max_mw.sum()
print('alt total', total_pmax_alt)

def parse_id(s):
    parts=s.split('_')
    if parts[0]=='ext': return 'ext_grid', int(parts[2])
    return parts[0], int(parts[1])

# configure using gen+sgen rule A, ext_grid p=0
targets=[]
for _,row in gen_df.iterrows():
    parts=row.gen_id.split('_')
    if parts[0]=='ext':
        typ='ext_grid'; j=int(parts[2]); pmax=0.0
    else:
        typ=parts[0]; j=int(parts[1]); pmax=row.p_max_mw
    targets.append((typ,j,pmax))
# But rule A denominator alt for gen/sgen, ext p=0
def configure_alt(net,h,q):
    net.load['p_mw']=h*orig_load
    mask=net.load.bus==6; net.load.loc[mask,'p_mw'] += q
    total_load=h*orig_load.sum()+q
    for typ,j,pmax in targets:
        if typ=='ext_grid':
            p=0.0
        else:
            p=pmax/total_pmax_alt*total_load
        if typ=='gen': net.gen.at[j,'p_mw']=p
        elif typ=='sgen': net.sgen.at[j,'p_mw']=p
        else: net.ext_grid.at[j,'p_mw']=p

def flows(net): return net.res_line['p_from_mw'].values.astype(float), net.res_trafo['p_hv_mw'].values.astype(float)
# branch list
branches=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'): typ='line'; idx=int(bid.split('_')[1])
    else: typ='trafo'; idx=int(bid.split('_')[1])
    branches.append((typ,idx,bid))
n_lines=len(net0.line); n_trafos=len(net0.trafo)

def run(net):
    pp.rundcpp(net, trafo_model='t')
    return flows(net)

# normal
n=copy.deepcopy(net0); configure_alt(n,1,0); bn_l,bn_t=run(n)
n=copy.deepcopy(net0); configure_alt(n,0,1); sn_l,sn_t=run(n)
base_norm=np.concatenate([bn_l,bn_t]); sens_norm=np.concatenate([sn_l,sn_t])
base_n1=np.zeros((len(branches),n_lines+n_trafos)); sens_n1=np.zeros_like(base_n1); valid=np.ones(len(branches),bool)
for k,(typ,idx,bid) in enumerate(branches):
    if bid=='line_9': valid[k]=False; continue
    n1=copy.deepcopy(net0)
    if typ=='line': n1.line.at[idx,'in_service']=False
    else: n1.trafo.at[idx,'in_service']=False
    nb=copy.deepcopy(n1); configure_alt(nb,1,0); lb,tb=run(nb); base_n1[k]=np.concatenate([lb,tb])
    ns=copy.deepcopy(n1); configure_alt(ns,0,1); lb,tb=run(ns); sens_n1[k]=np.concatenate([lb,tb])
print('alt coeffs done')

norm_lim=limits['normal_mw'].values; emerg_lim=limits['emergency_mw'].values
h=load_profile['h'].values
def interval(ht):
    lo=-1e9; hi=1e9
    a=base_norm*ht; b=sens_norm
    for j in range(len(a)):
        c=norm_lim[j]
        if b[j]>0: lo=max(lo,(-c-a[j])/b[j]); hi=min(hi,(c-a[j])/b[j])
        elif b[j]<0: lo=max(lo,(c-a[j])/b[j]); hi=min(hi,(-c-a[j])/b[j])
        else:
            if abs(a[j])>c+1e-9: return None,None
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        a=base_n1[k]*ht; b=sens_n1[k]
        for j in range(len(a)):
            if j==k: continue
            c=emerg_lim[j]
            if b[j]>0: lo=max(lo,(-c-a[j])/b[j]); hi=min(hi,(c-a[j])/b[j])
            elif b[j]<0: lo=max(lo,(c-a[j])/b[j]); hi=min(hi,(-c-a[j])/b[j])
            else:
                if abs(a[j])>c+1e-9: return None,None
    return lo,hi
lb=np.zeros(T); ub=np.zeros(T)
for t in range(T):
    lo,hi=interval(h[t]); lo=max(lo,P-0.3*P); hi=min(hi,P+0.15*P); lb[t]=lo; ub[t]=hi
print('alt ub min',ub.min(),'lb max',lb.max())
# solve LP
c=np.zeros(2*T); c[:T]=1
A=[]; b=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); b.append(ub[t]-P)
for t in range(T):
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); b.append(P-lb[t])
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A.append(row); b.append(0)
for t in range(T):
    if t+1<=D: continue
    m=t-D; row=np.zeros(2*T); row[:m+1]=1; row[T:T+t+1]=-1; A.append(row); b.append(0)
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1; beq=[0]
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=beq,bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T,method='highs')
print('alt success',res.success,res.fun)