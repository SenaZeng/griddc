import pandapower as pp, pandas as pd, numpy as np, copy, json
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
limits_arr=limits.normal_mw.values.astype(float)  # 38
h=lp.h.values.astype(float)

# base_flow and coef
base_flow=np.zeros((T, len(limits_arr)))
coef=np.zeros(len(limits_arr))
for t in range(T):
    inj_base = cap/total_cap*(B*h[t]) - L0*h[t]
    base_flow[t,:] = -PTDF @ inj_base
inj_delta = cap/total_cap - e22
coef = -PTDF @ inj_delta
print('base_flow min/max', base_flow.min(), base_flow.max())
print('coef min/max', coef.min(), coef.max())
print('limits min/max', limits_arr.min(), limits_arr.max())
# total capacity slack per hour
slack_total=total_cap - B*h
print('total load max', B*h.max(), 'total cap', total_cap, 'min slack', slack_total.min())

# Rigid P: manual upper bound
upper=[]
lower=[]
violations=[]
for t in range(T):
    for k,c in enumerate(coef):
        b=base_flow[t,k]; L=limits_arr[k]
        if c>0:
            upper.append((L-b)/c)  # base+cP<=L
            lower.append(-(L+b)/c) # -base-cP<=L -> P>=-(L+b)/c
        elif c<0:
            upper.append((L+b)/(-c)) # -base-cP<=L -> (-c)P <= L+b
            lower.append((L-b)/c)  # base+cP<=L -> c P <= L-b -> P >= (L-b)/c? Wait c<0 divide c flips, P >= (L-b)/c
        else:
            if abs(b)>L+1e-9:
                violations.append((t,k))
rigid_ub=min(upper)
rigid_lb=max(lower+[0])
print('rigid upper min', rigid_ub, 'lower max', rigid_lb, 'violations', len(violations))
# Also total load limit P <= min slack_total
rigid_total_ub=slack_total.min()
print('rigid total ub', rigid_total_ub)
rigid_value=min(rigid_ub, rigid_total_ub)
print('rigid_value', rigid_value)

# Let's also solve rigid via linprog with one var P
# constraints: for each t,k: c*P <= L-b ; -c*P <= L+b ; P <= slack_total[t]
A=[]; bvec=[]
for t in range(T):
    for k,c in enumerate(coef):
        b=base_flow[t,k]; L=limits_arr[k]
        A.append([c]); bvec.append(L-b)
        A.append([-c]); bvec.append(L+b)
    A.append([1.0]); bvec.append(slack_total[t])
A=np.array(A); bvec=np.array(bvec)
res=linprog([-1], A_ub=A, b_ub=bvec, bounds=[(0,None)], method='highs')
print('rigid linprog', res.success, res.x if res.success else res.message, 'fun', -res.fun if res.success else None)
