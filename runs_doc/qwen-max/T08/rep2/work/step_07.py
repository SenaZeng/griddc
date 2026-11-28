import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

L=np.load('L.npy'); U=np.load('U.npy'); T=24
alpha, beta, D = 0.30, 0.15, 4
# vars: P, d[0..23], c[0..23]
n=1+2*T
cobj=np.zeros(n); cobj[0]=-1
rows=[]; rhs=[]; sense=[]
def add(coefs, b, s):
    rows.append(coefs); rhs.append(b); sense.append(s)
for t in range(T):
    # consumption <= U_t
    r=np.zeros(n); r[0]=1; r[1+t]=-1; r[1+T+t]=1; add(r,U[t],'<')
    # consumption >= L_t
    r=np.zeros(n); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; add(r,-L[t],'<')
    # d_t <= alpha P
    r=np.zeros(n); r[0]=-alpha; r[1+t]=1; add(r,0,'<')
    # c_t <= beta P
    r=np.zeros(n); r[0]=-beta; r[1+T+t]=1; add(r,0,'<')
    # C_t <= D_t
    r=np.zeros(n); r[1+T:1+T+t+1]=1; r[1:1+t+1]=-1; add(r,0,'<')
    # C_t >= D_{t-D}
    if t-D>=0:
        r=np.zeros(n); r[1:1+t-D+1]=1; r[1+T:1+T+t+1]=-1; add(r,0,'<')
# final balance C_24 = D_24
r=np.zeros(n); r[1:1+T]=1; r[1+T:1+T+T]=-1; add(r,0,'=')

Aub=np.array([r for r,s in zip(rows,sense) if s=='<']); bub=np.array([b for b,s in zip(rhs,sense) if s=='<'])
Aeq=np.array([r for r,s in zip(rows,sense) if s=='=']); beq=np.array([b for b,s in zip(rhs,sense) if s=='='])
bounds=[(0,None)]+[(0,None)]*(2*T)
res=linprog(cobj,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(res.status, res.message)
P=res.x[0]; d=res.x[1:1+T]; c=res.x[1+T:]
print('P flex =',P)
cons=P-d+c
for t in range(T):
    print(t+1, 'U=%.3f'%U[t], 'cons=%.4f'%cons[t], 'd=%.4f'%d[t], 'c=%.4f'%c[t])
Dcum=np.cumsum(d); Ccum=np.cumsum(c)
print('backlog', np.round(Dcum-Ccum,4))
print('final balance', Dcum[-1]-Ccum[-1])
json.dump({'P':float(P),'d':d.tolist(),'c':c.tolist(),'rigid':float(U.min())}, open('lp_result.json','w'))