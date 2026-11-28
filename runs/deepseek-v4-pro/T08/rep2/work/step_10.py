import pandas as pd, numpy as np
coeffs = np.load('coeffs.npz')
F0_line = coeffs['F0_line']; F0_trafo = coeffs['F0_trafo']
s_line = coeffs['s_line']; s_trafo = coeffs['s_trafo']
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile.h.values
# branch limits in order: lines 0..32 then trafos 0..4
L = limits.normal_mw.values  # 38
F0 = np.concatenate([F0_line, F0_trafo])
s = np.concatenate([s_line, s_trafo])
print('lengths', len(L), len(F0), len(s))
# rigid max P: need for all b,t: |h_t F0_b + s_b P| <= L_b
P_upper = np.inf
bind_info=[]
for b in range(len(L)):
    for t in range(24):
        ht = h[t]
        c = ht*F0[b]
        # s*P <= L-c  and -s*P <= L+c
        if s[b] > 1e-12:
            u = (L[b]-c)/s[b]
        elif s[b] < -1e-12:
            u = (-L[b]-c)/s[b]  # because -s*P <= L+c => P <= (L+c)/(-s)
        else:
            # s=0: constraint |c|<=L; if violated no P can fix
            if abs(c)>L[b]+1e-9:
                print('s=0 violation', b, t, c, L[b])
            continue
        if u < P_upper:
            P_upper = u
            bind_info=[b,t,c,s[b],L[b],u]
print('rigid P upper', P_upper)
print('binding', bind_info)
# print limiting branches top
rows=[]
for b in range(len(L)):
    for t in range(24):
        c = h[t]*F0[b]
        if abs(s[b])>1e-12:
            u = (L[b]-c)/s[b] if s[b]>0 else (-L[b]-c)/s[b]
        else:
            u = np.inf if abs(c)<=L[b]+1e-9 else -np.inf
        rows.append((u,b,t,c,s[b],L[b], limits.branch_id[b]))
rows_sorted = sorted(rows, key=lambda x: x[0])
print('top 10')
for r in rows_sorted[:10]:
    print(r)
