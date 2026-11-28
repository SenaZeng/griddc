import numpy as np, pandas as pd
from scipy.optimize import linprog

A_line=np.load('A_line.npy'); A_trafo=np.load('A_trafo.npy')
B_line=np.load('B_line.npy'); B_trafo=np.load('B_trafo.npy')
L=pd.read_csv('limits.csv').normal_mw.values
A=np.concatenate([A_line,A_trafo]); B=np.concatenate([B_line,B_trafo])
h=pd.read_csv('load_profile.csv')['h'].values
# Rigid LP: variable P>=0, minimize -P, constraints for each k,t
A_ub=[]; b_ub=[]
for k in range(len(L)):
    for t_idx,ht in enumerate(h):
        A_ub.append([B[k]]); b_ub.append(L[k]-A[k]*ht)
        A_ub.append([-B[k]]); b_ub.append(L[k]+A[k]*ht)
res=linprog([-1], A_ub=np.array(A_ub), b_ub=np.array(b_ub), bounds=[(0,None)], method='highs')
print(res.success, res.fun, res.x)
