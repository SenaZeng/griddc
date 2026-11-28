import numpy as np, pandas as pd
from scipy.optimize import linprog
A=np.load('A.npy');B=np.load('B.npy');C=np.load('C.npy')
net_pt=3405.0
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=2807.535; lid=lim.normal_mw.values
T=24; nb=len(lid); phi=0.3; rho=0.15; D=4
g=A/PT+C
e=np.array([h[t]*(L*A/PT+B) for t in range(T)])
# vars: x0=P, x[1+t]=d_t, x[1+T+t]=r_t
n=1+2*T
def idx_d(t): return 1+t
def idx_r(t): return 1+T+t
Aub=[];bub=[];Aeq=[];beq=[]
for t in range(T):
    for i in range(nb):
        # g_i*P - g_i*d + g_i*r <= lid - e
        row=np.zeros(n); row[0]=g[i]; row[idx_d(t)]=-g[i]; row[idx_r(t)]=g[i]
        Aub.append(row); bub.append(lid[i]-e[t,i])
        row=-row; Aub.append(row); bub.append(lid[i]+e[t,i])
for t in range(T):
    row=np.zeros(n); row[0]=-phi; row[idx_d(t)]=1; Aub.append(row); bub.append(0.0)
    row=np.zeros(n); row[0]=-rho; row[idx_r(t)]=1; Aub.append(row); bub.append(0.0)
    # R(t)-C(t) <=0
    row=np.zeros(n); row[idx_r(t)]=1; row[idx_d(t)]=-1
    for s in range(t): row[idx_r(s)]+=1; row[idx_d(s)]-=1
    Aub.append(row); bub.append(0.0)
    # C(t-4)-R(t)<=0
    row=np.zeros(n)
    for s in range(max(0,t-D),0): pass
    for s in range(0, max(0,t-D+1)): row[idx_d(s)]+=1   # s+1 <= t-D  -> s<=t-D-1 ... careful
    for s in range(0,t+1): row[idx_r(s)]-=1
    Aub.append(row); bub.append(0.0)
# fix C(t-4) indexing: C(t-4) = sum d(1..t-4) => indices s with s+1<=t-D => s<=t-D-1
Aub=[];bub=[];Aeq=[];beq=[]
for t in range(T):
    for i in range(nb):
        row=np.zeros(n); row[0]=g[i]; row[idx_d(t)]=-g[i]; row[idx_r(t)]=g[i]
        Aub.append(row); bub.append(lid[i]-e[t,i])
        row=-row; Aub.append(row); bub.append(lid[i]+e[t,i])
for t in range(T):
    row=np.zeros(n); row[0]=-phi; row[idx_d(t)]=1; Aub.append(row); bub.append(0.0)
    row=np.zeros(n); row[0]=-rho; row[idx_r(t)]=1; Aub.append(row); bub.append(0.0)
    row=np.zeros(n); row[idx_r(t)]=1; row[idx_d(t)]=-1
    for s in range(t): row[idx_r(s)]+=1; row[idx_d(s)]-=1
    Aub.append(row); bub.append(0.0)
    row=np.zeros(n)
    for s in range(0, t-D): row[idx_d(s)]+=1
    for s in range(0,t+1): row[idx_r(s)]-=1
    Aub.append(row); bub.append(0.0)
row=np.zeros(n)
for s in range(T): row[idx_r(s)]+=1; row[idx_d(s)]-=1
Aeq.append(row); beq.append(0.0)
bounds=[(0,None)]+[(0,None)]*(2*T)
c=np.zeros(n); c[0]=-1
res=linprog(c,A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=np.array(Aeq),b_eq=np.array(beq),bounds=bounds,method='highs')
print(res.status,res.message)
print("Pflex",res.x[0])
d=res.x[1:1+T]; r=res.x[1+T:]
print("d",np.round(d,3)); print("r",np.round(r,3))
print("C",np.round(np.cumsum(d),3)); print("R",np.round(np.cumsum(r),3))
print("Pdc",np.round(res.x[0]-d+r,3))
