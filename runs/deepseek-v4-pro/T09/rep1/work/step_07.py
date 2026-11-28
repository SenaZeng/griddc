import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

data = np.load('coeffs.npz')
line_a = data['line_a']; line_b = data['line_b']
trafo_a = data['trafo_a']; trafo_b = data['trafo_b']
alpha = np.concatenate([line_a, trafo_a])
beta = np.concatenate([line_b, trafo_b])
limits_df = pd.read_csv('limits.csv')
# build F in same order: lines 0..32 then trafo 0..4
line_lim = limits_df[limits_df.branch_id.str.startswith('line_')].copy()
trafo_lim = limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx'] = line_lim.branch_id.str.split('_').str[1].astype(int)
trafo_lim['idx'] = trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim = line_lim.sort_values('idx')
trafo_lim = trafo_lim.sort_values('idx')
F = np.concatenate([line_lim.normal_mw.values, trafo_lim.normal_mw.values])
h = pd.read_csv('load_profile.csv').h.values.astype(float)
T = len(h)
assert T==168
nK = len(alpha)
print('nK', nK, 'T', T)
# rigid first
P_upper = np.inf
P_lower = 0.0
violated=[]
for t in range(T):
    ht = h[t]
    for k in range(nK):
        a = alpha[k]*ht
        b = beta[k]
        Fk = F[k]
        if b > 1e-12:
            # -F <= a + bP <= F
            lo = (-Fk - a)/b  # P >= lo
            hi = (Fk - a)/b   # P <= hi
            P_upper = min(P_upper, hi)
            P_lower = max(P_lower, lo)
        elif b < -1e-12:
            # multiply by negative: a+bP <= F -> bP <= F-a -> P >= (F-a)/b
            # a+bP >= -F -> bP >= -F-a -> P <= (-F-a)/b
            lo = (Fk - a)/b  # P >=? careful
            # Let's derive for b<0: 
            # constraint1: a + bP <= F => bP <= F-a => P >= (F-a)/b (since dividing by negative flips)
            # constraint2: a + bP >= -F => bP >= -F-a => P <= (-F-a)/b
            lower = (Fk - a)/b
            upper = (-Fk - a)/b
            P_upper = min(P_upper, upper)
            P_lower = max(P_lower, lower)
        else:
            if abs(a) > Fk + 1e-9:
                violated.append((t,k,a,Fk))
print('rigid P_upper', P_upper, 'P_lower', P_lower, 'violated zero-beta', len(violated))
rigid_value = P_upper if P_upper >= P_lower and np.isfinite(P_upper) else 0.0
print('rigid_value', rigid_value)

# LP flexible
# variable order: P, d[0..T-1], r[0..T-1]
nvar = 1 + 2*T
rows=[]; cols=[]; vals=[]; rhs=[]
row_idx=0

def add_row(coef_dict, b):
    global row_idx
    for col, val in coef_dict.items():
        rows.append(row_idx); cols.append(col); vals.append(val)
    rhs.append(b)
    row_idx += 1

# flow constraints
for t in range(T):
    ht=h[t]
    for k in range(nK):
        b = beta[k]
        a = alpha[k]*ht
        # upper: b*P - b*d_t + b*r_t <= F - a
        add_row({0:b, 1+t:-b, 1+T+t:b}, F[k]-a)
        # lower: -b*P + b*d_t - b*r_t <= F + a
        add_row({0:-b, 1+t:b, 1+T+t:-b}, F[k]+a)
# d/r upper ratio
for t in range(T):
    add_row({0:-0.3, 1+t:1.0}, 0.0)
    add_row({0:-0.15, 1+T+t:1.0}, 0.0)
# R(t) <= C(t): sum r_s - sum d_s <=0
for t in range(T):
    coef={}
    for s in range(t+1):
        coef[1+s] = -1.0
        coef[1+T+s] = 1.0
    add_row(coef, 0.0)
# C(t-6) <= R(t): sum d_{s<=t-6} - sum r_{s<=t} <=0
for t0 in range(6,T): # hour index t0 = t-1, t=t0+1>=7
    coef={}
    for s in range(t0-6+1): # d 1..t0-6 0-based s<=t0-6
        coef[1+s] = 1.0
    for s in range(t0+1): # r 1..t0
        coef[1+T+s] = -1.0
    add_row(coef, 0.0)

A_ub = csr_matrix((vals,(rows,cols)), shape=(row_idx,nvar))
b_ub = np.array(rhs)
# equality: sum d - sum r = 0
eq_rows=[]; eq_cols=[]; eq_vals=[]
for s in range(T):
    eq_rows.append(0); eq_cols.append(1+s); eq_vals.append(1.0)
    eq_rows.append(0); eq_cols.append(1+T+s); eq_vals.append(-1.0)
A_eq = csr_matrix((eq_vals,(eq_rows,eq_cols)), shape=(1,nvar))
b_eq = np.array([0.0])
c = np.zeros(nvar); c[0]=-1.0
bounds = [(0, None)] + [(0, None)]*(2*T)
print('A_ub shape', A_ub.shape, 'n rows', row_idx)
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.success, res.message)
print('flexible P', -res.fun if res.success else None)
print('fun', res.fun)
# save LP result maybe
if res.success:
    P = res.x[0]
    d=res.x[1:1+T]; r=res.x[1+T:1+2*T]
    print('P',P,'max d/r', d.max(), r.max(), 'd<=0.3P', d.max()<=0.3*P+1e-6, 'r<=0.15P', r.max()<=0.15*P+1e-6)
    C=np.cumsum(d); R=np.cumsum(r)
    print('C,R end', C[-1], R[-1])
    # check flow max margin
    for t in range(T):
        x=P - d[t] + r[t]
        fl=alpha*h[t]+beta*x
        if np.max(np.abs(fl)-F)>1e-5:
            print('viol t',t,'max',np.max(np.abs(fl)-F)); break
    print('flow max over abs-F', max(np.max(np.abs(alpha*h[t]+beta*(P-d[t]+r[t]))-F) for t in range(T)))
    print('binding branches/times')
    for k in range(nK):
        vals=[]
        for t in range(T):
            x=P-d[t]+r[t]
            fl=alpha[k]*h[t]+beta[k]*x
            vals.append(abs(fl)-F[k])
        if max(vals)>-1e-6:
            print(k, F[k], max(vals), np.argmax(vals))
    np.savez('lp_result.npz', P=P, d=d, r=r)
