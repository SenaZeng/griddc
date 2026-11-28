import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
T=24
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum(); B=load_bus.sum()
cap_bus=gens.groupby('bus')['p_max_mw'].sum()
n=len(net.bus)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
PTDF_l=np.load('PTDF_l.npy'); PTDF_t=np.load('PTDF_t.npy')
PTDF=np.vstack([PTDF_l, PTDF_t])
limits_arr=limits.normal_mw.values.astype(float)
h=lp.h.values.astype(float)
base_flow=np.zeros((T, len(limits_arr)))
for t in range(T):
    inj_base = cap/total_cap*(B*h[t]) - L0*h[t]
    base_flow[t,:] = -PTDF @ inj_base
coef = -PTDF @ (cap/total_cap - e22)

# Build LP
# variables: 0 P, 1..24 d_t, 25..48 r_t
N=1+2*T
P_idx=0
def d_idx(t): return 1+t  # t=0..23
def r_idx(t): return 25+t

A=[]; b=[]
def add(coeffs, rhs):
    A.append(coeffs); b.append(rhs)

def zero():
    return [0.0]*N

for t in range(T):
    # d upper: d_t - 0.3P <= 0
    row=zero(); row[P_idx]=-0.3; row[d_idx(t)]=1.0; add(row,0)
    # r upper: r_t - 0.15P <=0
    row=zero(); row[P_idx]=-0.15; row[r_idx(t)]=1.0; add(row,0)
    # q nonneg: -P + d_t - r_t <=0
    row=zero(); row[P_idx]=-1.0; row[d_idx(t)]=1.0; row[r_idx(t)]=-1.0; add(row,0)
    # total generation: P - d + r <= slack_total[t]
    row=zero(); row[P_idx]=1.0; row[d_idx(t)]=-1.0; row[r_idx(t)]=1.0; add(row, total_cap - B*h[t])
    # R(t) <= C(t): sum_{s<=t} r_s - sum_{s<=t} d_s <=0
    row=zero()
    for s in range(t+1):
        row[r_idx(s)] += 1.0
        row[d_idx(s)] -= 1.0
    add(row,0)
    # R(t) >= C(t-4): -R(t) + C(t-4) <=0, C(t-4)=0 for t<=4 (i.e., t index 0..3 if t is hour? Need careful)
    # t as 0-based hour index. Constraint for hour t+1: C(t+1-4) = C(t-3) (if t-3 <=0 ->0)
    # Let's compute for each t=0..23, k=t-4+1? Wait hour t_1=1..24. R(t_1) >= C(t_1-4), where C(<=0)=0.
    # For t_1>=5, C(t_1-4)=sum_{s=1}^{t_1-4} d_s = d indices 0..t_1-5. In 0-based t=t_1-1, lower sum d indices 0..t-4 inclusive (t_1-5). So if t>=4, sum d[0..t-4].
    # So for 0-based t>=4: sum_{s<=t} r - sum_{s=0}^{t-4} d >=0.
    # If t<4, constraint -sum r <=0 (trivial). We'll include all with upper d sum 0 for t<4.
    if t>=4:
        row=zero()
        for s in range(t+1):
            row[r_idx(s)] -= 1.0
        for s in range(0, t-4+1):
            row[d_idx(s)] += 1.0
        add(row,0)
    # Branch flow constraints
    for k,c in enumerate(coef):
        L=limits_arr[k]; base=base_flow[t,k]
        # flow = base + c*(P-d+r) <= L
        row=zero(); row[P_idx]=c; row[d_idx(t)]=-c; row[r_idx(t)]=c
        add(row, L-base)
        # -flow = -base - c*(P-d+r) <= L
        row=zero(); row[P_idx]=-c; row[d_idx(t)]=c; row[r_idx(t)]=-c
        add(row, L+base)

# equality R(T)=C(T): sum r - sum d =0
Aeq=[]; beq=[]
row=zero()
for t in range(T):
    row[r_idx(t)] += 1.0
    row[d_idx(t)] -= 1.0
Aeq.append(row); beq.append(0.0)

A=np.array(A); b=np.array(b); Aeq=np.array(Aeq); beq=np.array(beq)
c_obj=np.zeros(N); c_obj[P_idx]=-1.0
bounds=[(0,None)]*N
print('LP sizes', A.shape, len(b))
res=linprog(c_obj, A_ub=A, b_ub=b, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print('success', res.success)
print('status', res.message)
print('P', res.x[P_idx])
print('fun', -res.fun)
if res.success:
    P=res.x[P_idx]
    d=res.x[1:25]; r=res.x[25:49]
    q=P - d + r
    print('d', d)
    print('r', r)
    print('q', q)
    print('q min max', q.min(), q.max())
    print('Cumulative d', np.cumsum(d))
    print('Cumulative r', np.cumsum(r))
    # check constraints max violation
    viol=0
    for t in range(T):
        for k,c in enumerate(coef):
            flow=base_flow[t,k]+c*q[t]
            if abs(flow)-limits_arr[k] > 1e-6:
                viol=max(viol, abs(flow)-limits_arr[k])
    print('flow viol max', viol)
    # binding branches
    bind=[]
    for t in range(T):
        for k,c in enumerate(coef):
            flow=base_flow[t,k]+c*q[t]
            if abs(abs(flow)-limits_arr[k]) < 1e-5:
                bind.append((t,k,flow,limits_arr[k], 'line_'+str(k) if k<33 else 'trafo_'+str(k-33)))
    print('binding count', len(bind))
    print(bind[:20])
    np.save('opt_flex.npy', res.x)
    with open('opt_flex.json','w') as f: json.dump({'P':P,'d':d.tolist(),'r':r.tolist(),'q':q.tolist()}, f)
