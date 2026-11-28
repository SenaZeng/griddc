import pickle, pandas as pd, numpy as np

with open('coeffs.pkl','rb') as f:
    coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
branch_ids=coeffs['branch_ids']
connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict()
e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()

# Build constraint list per branch type
# For normal: all branches
normal_cons=[]
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    bg = coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc = coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    lim = n_limits[b]
    normal_cons.append((b, bg, dc, lim, 'normal'))

n1_cons=[]
for j, conn in zip(branch_ids, connected):
    if not conn:
        continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ, idx = b.split('_')[0], int(b.split('_')[1])
        bg = out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc = out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        lim = e_limits[b]
        n1_cons.append((j,b,bg,dc,lim))
print('normal cons', len(normal_cons), 'n1 cons', len(n1_cons))

def feasible_interval(h):
    L=-np.inf; U=np.inf
    infeas=[]
    for (b,bg,dc,lim,typ) in normal_cons:
        # |bg+dc*x|<=lim
        if abs(dc)<1e-12:
            if abs(bg)>lim+1e-9:
                infeas.append((b,bg,dc,lim))
            continue
        lo=(-lim-bg)/dc; hi=(lim-bg)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for (j,b,bg,dc,lim) in n1_cons:
        if abs(dc)<1e-12:
            if abs(bg)>lim+1e-9:
                infeas.append((j,b,bg,dc,lim))
            continue
        lo=(-lim-bg)/dc; hi=(lim-bg)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    return L,U,infeas

hours=profile['h'].values
intervals=[]
for t,h in enumerate(hours, start=1):
    L,U,infeas=feasible_interval(h)
    intervals.append((L,U))
    if infeas:
        print('hour',t,'h',h,'infeasible constraints',infeas[:5])
print('intervals computed')
for i,(L,U) in enumerate(intervals[:10]):
    print(i+1, hours[i], L, U)
print('P=',157.3)
print('hours P feasible', sum(1 for L,U in intervals if L<=157.3<=U))
# print tight bounds overall
Lmin=min(L for L,U in intervals); Umax=max(U for L,U in intervals)
print('L min', Lmin, 'U max', Umax)
# find hours with min U and max L
print('min U hour', np.argmin([U for L,U in intervals])+1, min(U for L,U in intervals))
print('max L hour', np.argmax([L for L,U in intervals])+1, max(L for L,U in intervals))
# print all intervals where U<200 or L>100 maybe
for i,(L,U) in enumerate(intervals):
    if U<200 or L>100:
        print(i+1, hours[i], 'L',L,'U',U)
