import pandapower as pp
import pandas as pd, numpy as np
from scipy.optimize import linprog

# Re-solve quickly to get exact x? Or use saved? We'll redo LP compact.
coeffs = np.load('coeffs.npz')
F0 = np.concatenate([coeffs['F0_line'], coeffs['F0_trafo']])
s = np.concatenate([coeffs['s_line'], coeffs['s_trafo']])
B = float(coeffs['B']); S = float(coeffs['S'])
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile.h.values.astype(float)
L = limits.normal_mw.values.astype(float)
T=24; n_branch=len(L); n_vars=1+2*T
P_idx=0; d_idx=lambda t:1+t-1; r_idx=lambda t:1+T+t-1
A_ub=[]; b_ub=[]
for t in range(1,T+1):
    row=np.zeros(n_vars); row[P_idx]=-0.3; row[d_idx(t)]=1; A_ub.append(row); b_ub.append(0)
for t in range(1,T+1):
    row=np.zeros(n_vars); row[P_idx]=-0.15; row[r_idx(t)]=1; A_ub.append(row); b_ub.append(0)
for t in range(1,T+1):
    row=np.zeros(n_vars)
    for i in range(1,t+1): row[r_idx(i)]+=1; row[d_idx(i)]-=1
    A_ub.append(row); b_ub.append(0)
for t in range(1,T+1):
    row=np.zeros(n_vars)
    upto=t-4
    if upto>0:
        for i in range(1,upto+1): row[d_idx(i)]+=1
    for i in range(1,t+1): row[r_idx(i)]-=1
    A_ub.append(row); b_ub.append(0)
for b in range(n_branch):
    sb=s[b]
    for t in range(1,T+1):
        ht=h[t-1]
        row=np.zeros(n_vars); row[P_idx]=sb; row[d_idx(t)]=-sb; row[r_idx(t)]=sb
        A_ub.append(row); b_ub.append(float(L[b]-ht*F0[b]))
        row=np.zeros(n_vars); row[P_idx]=-sb; row[d_idx(t)]=sb; row[r_idx(t)]=-sb
        A_ub.append(row); b_ub.append(float(L[b]+ht*F0[b]))
row=np.zeros(n_vars)
for i in range(1,T+1): row[r_idx(i)]+=1; row[d_idx(i)]-=1
A_eq=[row]; b_eq=[0]
res=linprog(c=[-1]+[0]*(n_vars-1), A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=np.array(A_eq), b_eq=np.array(b_eq), bounds=[(0,None)]*n_vars, method='highs')
print('success',res.success,'P',res.x[0])
P=res.x[0]; d=res.x[1:25]; r=res.x[25:49]
Xdc = P - d + r
# run pandapower verification
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_p = net.load.p_mw.copy()

def run_scenario(t):
    ht = h[t-1]
    xdc = Xdc[t-1]
    X = ht*B + xdc
    n = pp.from_json('network.json')
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = load_p[idx]*ht
    pp.create_load(n, 22, p_mw=xdc, q_mvar=0)
    for idx in n.gen.index:
        p = gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].iloc[0]
        n.gen.at[idx,'p_mw'] = p/S*X
    for idx in n.sgen.index:
        p = gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].iloc[0]
        n.sgen.at[idx,'p_mw'] = p/S*X
    pp.create_sgen(n, 12, p_mw=197.0/S*X, q_mvar=0)
    pp.rundcpp(n, trafo_model='pi', init='flat')
    return n
max_viol=[]
for t in range(1,T+1):
    n=run_scenario(t)
    flows=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    viol=np.abs(flows)-L
    if viol.max()>1e-6:
        print('violation t',t,'max',viol.max(), 'branch', limits.branch_id[viol.argmax()], flows[viol.argmax()], L[viol.argmax()])
    max_viol.append(viol.max())
print('max over all', max(max_viol))
print('min max margin', min((L-np.abs(flows)).min() for t in range(1,T+1)) if False else '')
# print line_9 margins
for t in range(1,T+1):
    n=run_scenario(t)
    fl=n.res_line.p_from_mw.values[9]
    print(t, 'h',h[t-1],'Xdc',Xdc[t-1],'line9',fl,'limit',L[9],'margin',L[9]-abs(fl))
