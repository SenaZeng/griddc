import pickle, pandas as pd, numpy as np

with open('coeffs_v2.pkl','rb') as f:
    coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict()
e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()

normal_cons=[]
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    bg = coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc = coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    lim = n_limits[b]
    normal_cons.append((b, bg, dc, lim))
n1_cons=[]
for j, conn in zip(branch_ids, connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ, idx = b.split('_')[0], int(b.split('_')[1])
        bg = out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc = out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        lim = e_limits[b]
        n1_cons.append((j,b,bg,dc,lim))

def feasible_interval(h):
    L=-np.inf; U=np.inf
    for (b,bg,dc,lim) in normal_cons:
        if abs(dc)<1e-12:
            if abs(bg)>lim+1e-9:
                return None
            continue
        lo=(-lim-bg)/dc; hi=(lim-bg)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for (j,b,bg,dc,lim) in n1_cons:
        if abs(dc)<1e-12:
            if abs(bg)>lim+1e-9:
                return None
            continue
        lo=(-lim-bg)/dc; hi=(lim-bg)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    if L>U+1e-9: return None
    return L,U

hours=profile['h'].values
intervals=[]
for t,h in enumerate(hours,1):
    res=feasible_interval(h)
    intervals.append(res)
    if res is None:
        print('hour',t,'infeasible')
print('infeasible count', sum(1 for r in intervals if r is None))
P=157.3
print('P feasible hours', sum(1 for r in intervals if r and r[0]<=P<=r[1]))
Lmin=min(r[0] for r in intervals if r); Umax=max(r[1] for r in intervals if r)
print('Lmin',Lmin,'Umax',Umax)
for i,(r) in enumerate(intervals[:20]):
    print(i+1, hours[i], r)
# find tight hours
tight=[]
for i,r in enumerate(intervals):
    if r:
        L,U=r
        if L>100 or U<250:
            tight.append((i+1,hours[i],L,U))
print('tight intervals:')
for t,h,L,U in tight[:50]:
    print(t,h,L,U)
