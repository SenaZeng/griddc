import numpy as np, scipy.sparse as sp, scipy.optimize as sopt, pandas as pd
T=168; P=158.4; s=np.load('s.npy')
nd=2*T
def idx(d_or_r,i): return i if d_or_r=='d' else T+i
A=[];b=[]
# 1. d_t - r_t >= s_t  ->  -d_t + r_t <= -s_t
for t in range(T):
    row=np.zeros(nd); row[t]=-1; row[T+t]=1; A.append(row); b.append(-s[t])
# 2. R_t - C_t <= 0
for t in range(T):
    row=np.zeros(nd); row[T:T+t+1]=1; row[:t+1]-=1; A.append(row); b.append(0)
# 3. C_{t-6} - R_t <= 0
for t in range(T):
    k=max(0,t-5)
    row=np.zeros(nd); row[:k]+=1; row[T:T+t+1]-=1; A.append(row); b.append(0)
# 4. equality sum r - sum d = 0
Ae=np.zeros((1,nd)); Ae[0,:T]=-1; Ae[0,T:]=1
A=np.array(A); b=np.array(b)
c=np.zeros(nd); c[:T]=1
bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T
res=sopt.linprog(c, A_ub=A, b_ub=b, A_eq=Ae, b_eq=[0], bounds=bounds, method='highs')
print(res.status, res.message, res.fun)
d=res.x[:T]; r=res.x[T:]
# round to reasonable precision to avoid numerical issues, then re-verify
d=np.round(d,6); r=np.round(r,6)
print("sum d",d.sum(),"sum r",r.sum())
print("min d-r-s", (d-r-s).min())
print("max r",r.max(),"max d",d.max())
np.save('d_raw.npy',d); np.save('r_raw.npy',r)
print(pd.DataFrame({'s':s,'d':d,'r':r}).head(30).to_string())