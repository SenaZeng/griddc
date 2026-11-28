import json, pandas as pd, numpy as np
with open('flow_coeffs.json') as f: records=json.load(f)
limits=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
hours=profile.h.values
P=157.3
normal_limits={r.branch_id:r.normal_mw for r in limits.itertuples()}
emerg_limits={r.branch_id:r.emergency_mw for r in limits.itertuples()}
# find for each hour global qmax and which branch/case
for h_idx in [8,16,32,56,80,104]:
    h=hours[h_idx]
    best=-1e9; best_info=None
    for case,rec in records.items():
        if rec is None: continue
        limdict = normal_limits if case=='normal' else emerg_limits
        for bid,coef in rec.items():
            a=coef['alpha']; b=coef['beta']; lim=limdict[bid]
            if abs(a)<1e-12: continue
            if a>0:
                ub=(lim-b*h)/a
            else:
                ub=(-lim-b*h)/a
            if ub>best:
                best=ub; best_info=(case,bid,a,b,lim)
    print('hour',h_idx+1,'h',h,'qmax global',best,'binding',best_info)
