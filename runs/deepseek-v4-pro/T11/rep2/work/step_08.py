import numpy as np, pandas as pd, json
coeff = np.load('flow_coeffs.npz', allow_pickle=True)
base_f0 = coeff['base_f0']; base_slope=coeff['base_slope']
types=coeff['types']; idxs=coeff['idxs']; connected=coeff['connected']
out_f0=coeff['out_f0']; out_slope=coeff['out_slope']
lim = np.load('limits_arrays.npz')
normal=lim['normal']; emergency=lim['emergency']
lp = pd.read_csv('load_profile.csv')
hs = lp['h'].values
n=len(hs)

def interval_for_h(h):
    lo = -np.inf; hi = np.inf
    # base
    f0=base_f0; sl=base_slope; L=normal
    for k in range(len(L)):
        a = sl[k]
        b = h*f0[k]
        if abs(a) < 1e-12:
            if abs(b) > L[k] + 1e-9:
                return None
        else:
            if a > 0:
                lo = max(lo, (-L[k]-b)/a)
                hi = min(hi, (L[k]-b)/a)
            else:
                lo = max(lo, (L[k]-b)/a)
                hi = min(hi, (-L[k]-b)/a)
    # outages connected
    for j in range(len(types)):
        if not connected[j]: continue
        f0=out_f0[j]; sl=out_slope[j]; L=emergency
        for k in range(len(L)):
            a=sl[k]; b=h*f0[k]
            if abs(a) < 1e-12:
                if abs(b) > L[k] + 1e-9:
                    return None
            else:
                if a > 0:
                    lo = max(lo, (-L[k]-b)/a)
                    hi = min(hi, (L[k]-b)/a)
                else:
                    lo = max(lo, (L[k]-b)/a)
                    hi = min(hi, (-L[k]-b)/a)
    if lo > hi + 1e-9:
        return None
    return (max(lo,0.0), hi)  # q can't be negative; but keep hi

res=[]
for t,h in enumerate(hs):
    iv=interval_for_h(h)
    if iv is None:
        print('empty interval at hour', t+1, 'h', h)
        res.append(None)
    else:
        res.append(iv)
        if t<5 or t%20==0:
            print(t+1, 'h', h, 'qmin', iv[0], 'qmax', iv[1])
# save intervals
np.save('q_intervals.npy', np.array([r if r is not None else [np.nan,np.nan] for r in res], dtype=float))
print('any empty?', any(r is None for r in res))
print('min qmin', min(r[0] for r in res if r), 'max qmax', max(r[1] for r in res if r))
