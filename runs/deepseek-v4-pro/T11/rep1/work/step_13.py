import numpy as np, pandas as pd
coeff=np.load('flow_coeffs_t.npz')
base_norm_l=coeff['base_norm_l']; base_norm_t=coeff['base_norm_t']
sens_norm_l=coeff['sens_norm_l']; sens_norm_t=coeff['sens_norm_t']
base_n1_l=coeff['base_n1_l']; base_n1_t=coeff['base_n1_t']
sens_n1_l=coeff['sens_n1_l']; sens_n1_t=coeff['sens_n1_t']
valid=coeff['valid']
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
h=load_profile['h'].values; T=len(h); P=158.4
norm_lim=limits['normal_mw'].values; emerg_lim=limits['emergency_mw'].values
base_norm=np.concatenate([base_norm_l, base_norm_t]); sens_norm=np.concatenate([sens_norm_l, sens_norm_t])
base_n1=np.concatenate([base_n1_l, base_n1_t], axis=1); sens_n1=np.concatenate([sens_n1_l, sens_n1_t], axis=1)

def interval_hour(ht):
    lo=-1e9; hi=1e9
    a=base_norm*ht; b=sens_norm
    for j in range(len(a)):
        c=norm_lim[j]; bj=b[j]; aj=a[j]
        if bj>0:
            lo=max(lo,(-c-aj)/bj); hi=min(hi,(c-aj)/bj)
        elif bj<0:
            lo=max(lo,(c-aj)/bj); hi=min(hi,(-c-aj)/bj)
        else:
            if abs(aj)>c+1e-9: return None,None
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        a=base_n1[k]*ht; b=sens_n1[k]
        for j in range(len(a)):
            if j==k: continue
            c=emerg_lim[j]; bj=b[j]; aj=a[j]
            if bj>0:
                lo=max(lo,(-c-aj)/bj); hi=min(hi,(c-aj)/bj)
            elif bj<0:
                lo=max(lo,(c-aj)/bj); hi=min(hi,(-c-aj)/bj)
            else:
                if abs(aj)>c+1e-9: return None,None
    return lo,hi

lb=np.zeros(T); ub=np.zeros(T)
for t in range(T):
    lo,hi=interval_hour(h[t])
    lo=max(lo, P-0.3*P); hi=min(hi, P+0.15*P)
    lb[t]=lo; ub[t]=hi
    if lo>hi+1e-9: print('infeasible hour',t+1,lo,hi)
np.save('q_intervals_t.npy', np.vstack([lb,ub]))
print('lb min/max',lb.min(),lb.max(),'ub min/max',ub.min(),ub.max())
# Compare with pi intervals
old=np.load('q_intervals.npy')
print('max diff lb',np.max(np.abs(old[0]-lb)),'ub',np.max(np.abs(old[1]-ub)))
# print first hours ub difference
for t in range(T):
    if abs(old[1,t]-ub[t])>1e-10:
        print('diff at',t+1,old[1,t],ub[t])
        break