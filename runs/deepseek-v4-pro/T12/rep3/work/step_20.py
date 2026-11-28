import pandapower as pp
import pandas as pd, numpy as np, pickle, warnings, time
from scipy.optimize import linprog
warnings.filterwarnings('ignore')

# Load data and coefficients
with open('coeffs_v2.pkl','rb') as f: coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv'); profile=pd.read_csv('load_profile.csv')
gens=pd.read_csv('generators.csv')
Ptot=float(gens.p_max_mw.sum())

# Recompute intervals and LP as before
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict(); e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()
normal_cons=[]
for b in branch_ids:
    typ,idx=b.split('_')[0],int(b.split('_')[1])
    bg=coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc=coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    normal_cons.append((b,bg,dc,n_limits[b]))
n1_cons=[]
for j,conn in zip(branch_ids,connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ,idx=b.split('_')[0],int(b.split('_')[1])
        bg=out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc=out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        n1_cons.append((j,b,bg,dc,e_limits[b]))

def interval(h):
    L=-np.inf; U=np.inf
    for b,bg,dc,lim in normal_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for j,b,bg,dc,lim in n1_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    if L>U+1e-9: return None
    return L,U

hours=profile['h'].values; T=len(hours); P=157.3; rmax=0.15*P
Ls=[]; Us=[]
for h in hours:
    L,U=interval(h); Ls.append(L); Us.append(U)
Ls=np.array(Ls); Us=np.array(Us)

n=T; N=2*n+1; d_idx=lambda t:t-1; r_idx=lambda t:n+t-1; phi_idx=2*n
c=np.zeros(N); c[phi_idx]=1.0
bounds=[(0,None)]*(2*n)+[(0,1.0)]
A=[]; b=[]
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=1; row[phi_idx]=-P; A.append(row); b.append(0)
for t in range(1,n+1):
    row=np.zeros(N); row[r_idx(t)]=1; A.append(row); b.append(rmax)
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=-1; row[r_idx(t)]=1; A.append(row); b.append(Us[t-1]-P)
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=1; row[r_idx(t)]=-1; A.append(row); b.append(P-Ls[t-1])
for t in range(1,n+1):
    row=np.zeros(N)
    for s in range(1,t+1):
        row[d_idx(s)]=-1; row[r_idx(s)]=1
    A.append(row); b.append(0)
for t in range(7,n+1):
    row=np.zeros(N)
    for s in range(1,t+1): row[r_idx(s)]=-1
    for s in range(1,t-6+1): row[d_idx(s)]=1
    A.append(row); b.append(0)
Aeq=np.zeros((1,N))
for s in range(1,n+1):
    Aeq[0,d_idx(s)]=-1; Aeq[0,r_idx(s)]=1
beq=[0]
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
phi=float(res.x[phi_idx]); d=res.x[:n]; r=res.x[n:2*n]
print('LP phi', phi, 'max d', d.max(), 'max r', r.max())
print('sum d', d.sum(), 'sum r', r.sum())
x=P-d+r
# Save schedule for later
np.savez_compressed('schedule.npz', d=d, r=r, phi=phi, x=x)
print('schedule saved')

# Now actual pandapower verification for all hours and all connected outages
net = pp.from_json('network.json')
Bg = float(net.load.p_mw.sum())
gen_pmax = net.gen.max_p_mw.values.astype(float).copy()
sgen_pmax = net.sgen.max_p_mw.values.astype(float).copy()
net.gen['min_p_mw']=0.0; net.sgen['min_p_mw']=0.0
net.ext_grid['min_p_mw']=-1e9; net.ext_grid['max_p_mw']=1e9
base_loads=net.load['p_mw'].astype(float).copy()
line_count=len(net.line); trafo_count=len(net.trafo)

def set_case(h, xx):
    total_load=h*Bg + xx
    s=total_load/Ptot
    net.gen.p_mw = gen_pmax*s
    net.sgen.p_mw = sgen_pmax*s
    for idx in net.load.index:
        val=h*base_loads[idx]
        if int(net.load.at[idx,'bus'])==7:
            val += xx
        net.load.at[idx,'p_mw']=val

def run_flows():
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)

# map branch id to (type,idx)
branch_parsed=[]
for b in branch_ids:
    typ,idx=b.split('_')[0],int(b.split('_')[1]); branch_parsed.append((b,typ,idx))
outage_list=[]
for b,conn in zip(branch_ids, connected):
    if conn:
        typ,idx=b.split('_')[0],int(b.split('_')[1])
        outage_list.append((b,typ,idx))

max_viol=0.0; max_viol_info=None
start=time.time()
for t_idx,h in enumerate(hours,1):
    xx=float(x[t_idx-1])
    # normal
    set_case(h,xx); run_flows()
    for b,typ,idx in branch_parsed:
        if typ=='line':
            flow=net.res_line.at[idx,'p_from_mw']
        else:
            flow=net.res_trafo.at[idx,'p_hv_mw']
        viol=abs(flow)-n_limits[b]
        if viol>max_viol:
            max_viol=viol; max_viol_info=('normal',t_idx,b,flow,n_limits[b])
    # outages
    for bj,typj,idxj in outage_list:
        if typj=='line': net.line.at[idxj,'in_service']=False
        else: net.trafo.at[idxj,'in_service']=False
        try:
            run_flows()
        except Exception as e:
            print('PF error', t_idx,bj,e); raise
        for b,typ,idx in branch_parsed:
            if b==bj: continue
            if typ=='line':
                flow=net.res_line.at[idx,'p_from_mw']
            else:
                flow=net.res_trafo.at[idx,'p_hv_mw']
            viol=abs(flow)-e_limits[b]
            if viol>max_viol:
                max_viol=viol; max_viol_info=('n1',t_idx,bj,b,flow,e_limits[b])
        if typj=='line': net.line.at[idxj,'in_service']=True
        else: net.trafo.at[idxj,'in_service']=True
    if t_idx%20==0:
        print('verified up to', t_idx, 'elapsed', time.time()-start, 'max_viol', max_viol)
print('full verification done elapsed', time.time()-start)
print('max_viol', max_viol, max_viol_info)
# Verify flex constraints
C=np.cumsum(d); R=np.cumsum(r)
print('no early max', np.max(R-C))
age_viol=0
for t in range(1,T+1):
    Ct6=C[t-7] if t>6 else 0.0
    if R[t-1] < Ct6-1e-6: age_viol=max(age_viol, Ct6-R[t-1])
print('age_viol', age_viol)
print('final backlog', C[-1]-R[-1])
print('d max/P', d.max()/P, 'phi', phi)
