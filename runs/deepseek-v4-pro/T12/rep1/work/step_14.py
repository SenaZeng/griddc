import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
T=168; P=157.3
qmin=np.load('qmin.npy'); qmax=np.load('qmax.npy'); qmin_eff=np.maximum(qmin,0)

def feasible(phi_val):
    n=2*T  # d,r
    lb=np.zeros(n); ub=np.zeros(n)
    ub[:T]=phi_val*P
    ub[T:]=0.15*P
    c=np.zeros(n)
    rows=[];cols=[];vals=[];b=[]
    def add(dic,rhs):
        for j,v in dic.items(): rows.append(len(b)); cols.append(j); vals.append(v)
        b.append(rhs)
    for t in range(T):
        add({T+t:1.0},0) # R_t<=C_t? Wait needs sum. Let's do properly.
    # Better reuse previous construction but no phi var.
    for t in range(T):
        d={}
        for s in range(t+1): d[T+s]=d.get(T+s,0)+1; d[s]=d.get(s,0)-1
        add(d,0)
    for t in range(6,T):
        d={}
        for s in range(t-5): d[s]=d.get(s,0)+1
        for s in range(t+1): d[T+s]=d.get(T+s,0)-1
        add(d,0)
    d={}
    for s in range(T): d[s]=d.get(s,0)+1; d[T+s]=d.get(T+s,0)-1
    add(d,0)
    for t in range(T):
        add({t:-1.0,T+t:1.0},qmax[t]-P)
        add({t:1.0,T+t:-1.0},P-qmin_eff[t])
    A=csr_matrix((vals,(rows,cols)),shape=(len(b),n))
    res=linprog(c,A_ub=A,b_ub=np.array(b),bounds=list(zip(lb,ub)),method='highs')
    return res.status, res.fun, res.message

for ph in [0.056, 0.05667, 0.05668, 0.057]:
    st,fun,msg=feasible(ph)
    print(ph, st, msg)
