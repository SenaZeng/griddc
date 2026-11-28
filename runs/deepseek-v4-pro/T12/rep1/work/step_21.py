import json, pandas as pd, numpy as np
with open('flow_coeffs.json') as f: records=json.load(f)
limits=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
hours=profile.h.values
P=157.3
normal_limits={r.branch_id:r.normal_mw for r in limits.itertuples()}
emerg_limits={r.branch_id:r.emergency_mw for r in limits.itertuples()}
# Find for each hour global qmax (min ub) and qmin (max lb)
for h_idx in [8,16,32,56,80,104]:
    h=hours[h_idx]
    ub_best=np.inf; lb_best=-np.inf
    ub_info=None; lb_info=None
    for case,rec in records.items():
        if rec is None: continue
        limdict = normal_limits if case=='normal' else emerg_limits
        for bid,coef in rec.items():
            a=coef['alpha']; b=coef['beta']; lim=limdict[bid]
            if abs(a)<1e-12: continue
            if a>0:
                ub=(lim-b*h)/a
                lb=(-lim-b*h)/a
            else:
                lb=(lim-b*h)/a
                ub=(-lim-b*h)/a
            if ub<ub_best:
                ub_best=ub; ub_info=(case,bid,a,b,lim,'ub')
            if lb>lb_best:
                lb_best=lb; lb_info=(case,bid,a,b,lim,'lb')
    print('hour',h_idx+1,'h',h,'ub_best',ub_best,ub_info,'lb_best',lb_best,lb_info)
