import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

data = np.load('coeffs.npz')
line_a = data['line_a']; line_b = data['line_b']
trafo_a = data['trafo_a']; trafo_b = data['trafo_b']
alpha = np.concatenate([line_a, trafo_a])
beta = np.concatenate([line_b, trafo_b])
limits_df = pd.read_csv('limits.csv')
line_lim = limits_df[limits_df.branch_id.str.startswith('line_')].copy()
trafo_lim = limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx'] = line_lim.branch_id.str.split('_').str[1].astype(int)
trafo_lim['idx'] = trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim = line_lim.sort_values('idx')
trafo_lim = trafo_lim.sort_values('idx')
F = np.concatenate([line_lim.normal_mw.values, trafo_lim.normal_mw.values])
h = pd.read_csv('load_profile.csv').h.values.astype(float)
T = len(h)
nK = len(alpha)
# rigid
P_upper = np.inf; P_lower = 0.0; violated=[]
for t in range(T):
    ht = h[t]
    for k in range(nK):
        a=alpha[k]*ht; b=beta[k]; Fk=F[k]
        if b>1e-12:
            hi=(Fk-a)/b; lo=(-Fk-a)/b
            P_upper=min(P_upper,hi); P_lower=max(P_lower,lo)
        elif b<-1e-12:
            # a+bP <= F -> P >= (F-a)/b
            # a+bP >= -F -> P <= (-F-a)/b
            lo=(Fk-a)/b; hi=(-Fk-a)/b
            P_upper=min(P_upper,hi); P_lower=max(P_lower,lo)
        else:
            if abs(a)>Fk+1e-9: violated.append((t,k,a,Fk))
print('rigid P_upper', P_upper, 'P_lower', P_lower, 'violated zero-beta', len(violated))
rigid_value = P_upper if P_upper>=P_lower and np.isfinite(P_upper) else 0.0

# LP
nvar=1+2*T
rows=[]; cols=[]; vals=[]; rhs=[]
row_idx=0
def add_row(coef,b):
    global row_idx
    for col,val in coef.items():
        rows.append(row_idx); cols.append(col); vals.append(val)
    rhs.append(b); row_idx+=1

for t in range(T):
    ht=h[t]
    for k in range(nK):
        b=beta[k]; a=alpha[k]*ht
        add_row({0:b, 1+t:-b, 1+T+t:b}, F[k]-a)
        add_row({0:-b, 1+t:b, 1+T+t:-b}, F[k]+a)
for t in range(T):
    add_row({0:-0.3, 1+t:1.0}, 0.0)
    add_row({0:-0.15, 1+T+t:1.0}, 0.0)
for t in range(T):
    coef={}
    for s in range(t+1):
        coef[1+s]=-1.0; coef[1+T+s]=1.0
    add_row(coef,0.0)
for t0 in range(6,T):
    coef={}
    for s in range(t0-6+1):
        coef[1+s]=1.0
    for s in range(t0+1):
        coef[1+T+s]=-1.0
    add_row(coef,0.0)

A_ub=csr_matrix((vals,(rows,cols)),shape=(row_idx,nvar))
b_ub=np.array(rhs)
eq_rows=[]; eq_cols=[]; eq_vals=[]
for s in range(T):
    eq_rows.append(0); eq_cols.append(1+s); eq_vals.append(1.0)
    eq_rows.append(0); eq_cols.append(1+T+s); eq_vals.append(-1.0)
A_eq=csr_matrix((eq_vals,(eq_rows,eq_cols)),shape=(1,nvar))
b_eq=np.array([0.0])
c=np.zeros(nvar); c[0]=-1.0
bounds=[(0,None)]+[(0,None)]*(2*T)
print('A_ub shape', A_ub.shape)
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
print(res.success,res.message)
P=res.x[0]
print('flexible P', P, 'fun', res.fun)
d=res.x[1:1+T]; r=res.x[1+T:1+2*T]
C=np.cumsum(d); R=np.cumsum(r)
print('max d/r', d.max(), r.max(), 'end C,R', C[-1],R[-1])
maxover=0
for t in range(T):
    x=P-d[t]+r[t]
    fl=alpha*h[t]+beta*x
    maxover=max(maxover,np.max(np.abs(fl)-F))
print('max flow over', maxover)
# binding branches
for k in range(nK):
    vals_arr=np.array([abs(alpha[k]*h[t]+beta[k]*(P-d[t]+r[t]))-F[k] for t in range(T)])
    if vals_arr.max()>-1e-6:
        print('binding branch',k,'F',F[k],'max',vals_arr.max(),'t',vals_arr.argmax())
np.savez('lp_result.npz',P=P,d=d,r=r)
print('rigid_value', rigid_value)
