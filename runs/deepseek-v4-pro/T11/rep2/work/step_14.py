import numpy as np, pandas as pd
from scipy.optimize import linprog
P=158.4; T=168
qmax_net=np.load('q_intervals.npy')[:,1]
hs=pd.read_csv('load_profile.csv')['h'].values
def solve(eps):
    ub_q=qmax_net-eps-P
    c=np.r_[np.ones(T), np.zeros(T)]
    bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T
    A_ub=[]; b_ub=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A_ub.append(row); b_ub.append(ub_q[t])
    for t in range(T):
        row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A_ub.append(row); b_ub.append(0.0)
    for hh in range(7,T+1):
        row=np.zeros(2*T); row[0:hh-6]=1; row[T:T+hh]=-1; A_ub.append(row); b_ub.append(0.0)
    A_eq=np.zeros((1,2*T)); A_eq[0,:T]=1; A_eq[0,T:]=-1; b_eq=[0.0]
    res=linprog(c,A_ub=np.array(A_ub),b_ub=np.array(b_ub),A_eq=A_eq,b_eq=np.array(b_eq),bounds=bounds,method='highs')
    return res.fun,res.x
for eps in [0,1e-6,1e-4,1e-3,0.005,0.01,0.02,0.05]:
    f,x=solve(eps)
    print('eps',eps,'obj',f,'sum d',x[:T].sum(),'max d',x[:T].max())
