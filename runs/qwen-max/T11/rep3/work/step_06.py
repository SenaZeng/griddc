import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack

dat = np.load('bounds.npz'); xlo=dat['xlo']; xhi=dat['xhi']
task=json.load(open('task.json')); P=task['P']; T=task['hours']; D=task['D']
phi=task['phi']; rho=task['rho']

# variables: d_0..d_{T-1}, r_0..r_{T-1}
rows=[]; rhs=[]
A = lil_matrix((2*T + T + (T-D) , 2*T))
b = np.zeros(A.shape[0])
k=0
for t in range(T):
    A[k,t]=1; A[k,T+t]=-1; b[k]=P-xlo[t]; k+=1     # d - r <= P - xlo
    A[k,t]=-1; A[k,T+t]=1; b[k]=xhi[t]-P; k+=1     # r - d <= xhi - P
for t in range(T):
    for s in range(t+1):
        A[k,s]=-1; A[k,T+s]=1                       # R(t)-C(t)<=0
    b[k]=0; k+=1
for t in range(D,T):
    for s in range(t-D+1):
        A[k,s]=1                                    # C(t-D)-R(t)<=0
    for s in range(t+1):
        A[k,T+s]=-1
    b[k]=0; k+=1
Aeq = lil_matrix((1,2*T)); Aeq[0,:T]=-1; Aeq[0,T:]=1
beq=[0.0]
c = np.concatenate([np.ones(T), np.zeros(T)])
bounds = [(0,phi*P)]*T + [(0,rho*P)]*T
res = linprog(c, A_ub=A.tocsr(), b_ub=b, A_eq=Aeq.tocsr(), b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
print('min total deferral MWh:', res.fun)
d = res.x[:T]; r = res.x[T:]
print('d sum', d.sum(), 'r sum', r.sum())
print('nonzero d hours:', np.where(d>1e-7)[0]+1)
print('nonzero r hours:', np.where(r>1e-7)[0]+1)
x = P - d + r
print('max violation of bounds:', np.max(xlo-x), np.max(x-xhi))
np.savez('plan.npz', d=d, r=r)
json.dump({'d':[float(v) for v in d], 'r':[float(v) for v in r]}, open('answer_raw.json','w'))