import numpy as np, pandas as pd
from scipy.optimize import linprog

coeffs = np.load('coeffs.npz')
F0 = np.concatenate([coeffs['F0_line'], coeffs['F0_trafo']])
s = np.concatenate([coeffs['s_line'], coeffs['s_trafo']])
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile.h.values.astype(float)
L = limits.normal_mw.values.astype(float)
# Rigid: variable P only
A_ub=[]; b_ub=[]
for b in range(len(L)):
    for t in range(24):
        # s*P <= L - hF0
        A_ub.append([s[b]])
        b_ub.append(L[b]-h[t]*F0[b])
        # -s*P <= L + hF0
        A_ub.append([-s[b]])
        b_ub.append(L[b]+h[t]*F0[b])
res=linprog(c=[-1], A_ub=np.array(A_ub), b_ub=np.array(b_ub), bounds=[(0,None)], method='highs')
print(res.success, res.x[0])
# formula tight
# print all upper bounds positive
mins=[]
for b in range(len(L)):
    for t in range(24):
        c=h[t]*F0[b]
        if s[b]>1e-14:
            u=(L[b]-c)/s[b]
        elif s[b]<-1e-14:
            u=(-L[b]-c)/s[b]
        else:
            continue
        mins.append((u,b,t))
print('min rigid', min(mins), 'P', min(mins)[0])
print('rigid P high precision', format(res.x[0], '.15f'))
print('flex P high precision', format(103.09577864588731, '.15f'))
