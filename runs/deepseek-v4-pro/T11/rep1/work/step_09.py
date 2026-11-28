import numpy as np, pandas as pd
coeff=np.load('flow_coeffs.npz')
base_norm_l=coeff['base_norm_l']; base_norm_t=coeff['base_norm_t']
sens_norm_l=coeff['sens_norm_l']; sens_norm_t=coeff['sens_norm_t']
base_n1_l=coeff['base_n1_l']; base_n1_t=coeff['base_n1_t']
sens_n1_l=coeff['sens_n1_l']; sens_n1_t=coeff['sens_n1_t']
valid=coeff['valid']
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
h=load_profile['h'].values
T=len(h)
P=158.4
# Combine branch coefficient arrays: lines then trafos, order in limits
norm_lim=limits['normal_mw'].values
emerg_lim=limits['emergency_mw'].values
base_norm=np.concatenate([base_norm_l, base_norm_t], axis=0) # length 38
sens_norm=np.concatenate([sens_norm_l, sens_norm_t], axis=0)
base_n1=np.concatenate([base_n1_l, base_n1_t], axis=1) # shape n_outages,38
sens_n1=np.concatenate([sens_n1_l, sens_n1_t], axis=1)

def interval_hour(ht):
    lo=-1e9; hi=1e9
    # normal constraints
    a=base_norm*ht; b=sens_norm
    # abs(a+bq) <= norm_lim
    for j in range(len(a)):
        c=norm_lim[j]; bj=b[j]; aj=a[j]
        if bj>0:
            lo=max(lo,(-c-aj)/bj); hi=min(hi,(c-aj)/bj)
        elif bj<0:
            lo=max(lo,(c-aj)/bj); hi=min(hi,(-c-aj)/bj)
        else:
            if abs(aj)>c+1e-9:
                return None,None
    # N-1 constraints
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        a=base_n1[k]*ht; b=sens_n1[k]
        for j in range(len(a)):
            if j==k: continue # outage branch not constrained? It is out, no flow. skip
            c=emerg_lim[j]; bj=b[j]; aj=a[j]
            if bj>0:
                lo=max(lo,(-c-aj)/bj); hi=min(hi,(c-aj)/bj)
            elif bj<0:
                lo=max(lo,(c-aj)/bj); hi=min(hi,(-c-aj)/bj)
            else:
                if abs(aj)>c+1e-9:
                    return None,None
    return lo,hi

lb=np.zeros(T); ub=np.zeros(T)
bad=[]
for t in range(T):
    lo,hi=interval_hour(h[t])
    # physical q bounds from d,r [0,0.3P], [0,0.15P]
    lo=max(lo, P-0.3*P) # 0.7P
    hi=min(hi, P+0.15*P) # 1.15P
    lb[t]=lo; ub[t]=hi
    if lo>hi+1e-9:
        bad.append((t+1,lo,hi))
print('T',T)
print('lb min/max', lb.min(), lb.max())
print('ub min/max', ub.min(), ub.max())
print('bad hours', bad[:10], len(bad))
# print hours where P outside interval (needs deferral)
for t in range(T):
    if P < lb[t]-1e-6 or P > ub[t]+1e-6:
        print('hour',t+1,'h',h[t],'lb',lb[t],'ub',ub[t], 'P',P)
# save intervals
np.save('q_intervals.npy', np.vstack([lb,ub]))
print('saved')