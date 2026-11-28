import json, pandas as pd, numpy as np
with open('flow_coeffs.json') as f:
    records = json.load(f)
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
P = 157.3
hours = profile.h.values
branches = limits.branch_id.tolist()
normal_limits = {r.branch_id: r.normal_mw for r in limits.itertuples()}
emerg_limits = {r.branch_id: r.emergency_mw for r in limits.itertuples()}

def q_bounds_for_case(rec, limit_dict):
    # returns qmin, qmax arrays for given branch alpha/beta and limits
    qmin = -np.inf; qmax = np.inf
    for bid, coef in rec.items():
        a = coef['alpha']; b = coef['beta']; lim = limit_dict[bid]
        # constraints: -lim <= a q + b h <= lim
        # For each hour h: compute q range
        # Upper a q <= lim - b h
        if abs(a) > 1e-12:
            # upper bound from upper constraint
            if a > 0:
                ub = (lim - b*hours)/a
            else:
                lb = (lim - b*hours)/a
            # lower bound from lower constraint -lim <= a q + b h => a q >= -lim - b h
            if a > 0:
                lb = (-lim - b*hours)/a
            else:
                ub = (-lim - b*hours)/a
            qmin = np.maximum(qmin, lb)
            qmax = np.minimum(qmax, ub)
        else:
            # a=0: beta*h must be within limits; if not, infeasible for all q
            if np.any(np.abs(b*hours) > lim + 1e-9):
                print('infeasible alpha zero branch', bid, b, lim)
    return qmin, qmax

qmin_global = -np.inf*np.ones(168)
qmax_global = np.inf*np.ones(168)
# normal
rec = records['normal']
qm, qx = q_bounds_for_case(rec, normal_limits)
qmin_global = np.maximum(qmin_global, qm); qmax_global = np.minimum(qmax_global, qx)
print('normal bounds first 10 min max')
print(qm[:10]); print(qx[:10])
# N-1
count = 0
for case, rec in records.items():
    if case == 'normal' or rec is None:
        continue
    qm, qx = q_bounds_for_case(rec, emerg_limits)
    qmin_global = np.maximum(qmin_global, qm); qmax_global = np.minimum(qmax_global, qx)
    count += 1
print('connected outage cases', count)
df = pd.DataFrame({'h':hours, 'qmin':qmin_global, 'qmax':qmax_global, 'Pmin':P - qmax_global, 'Pmax':P + 0.15*P})
print(df.head(20))
print('qmin min/max', qmin_global.min(), qmin_global.max())
print('qmax min/max', qmax_global.min(), qmax_global.max())
print('any qmin > qmax?', np.any(qmin_global > qmax_global + 1e-9))
print('hours qmax<P?', np.where(qmax_global < P-1e-9)[0])
print('hours qmin>P+0.15P?', np.where(qmin_global > P+0.15*P+1e-9)[0])
print('hours qmin>P?', np.where(qmin_global > P+1e-9)[0])
print('hours qmax<P?', np.where(qmax_global < P-1e-9)[0])
np.save('qmin.npy', qmin_global); np.save('qmax.npy', qmax_global)
