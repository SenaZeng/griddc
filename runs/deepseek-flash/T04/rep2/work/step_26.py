import numpy as np, pickle
from scipy.optimize import linprog
d=pickle.load(open('model.pkl','rb'))
f,t,b,load_bus,gen_bus,gmax,ng,G=d['f'],d['t'],d['b'],d['load_bus'],d['gen_bus'],d['gmax'],d['ng'],d['G']
normal,emer,conts,nb,nl=d['normal'],d['emer'],d['conts'],d['nb'],d['nl']
e1=np.zeros(nb); e1[1]=-1.0
def makeM(idx):
    C=np.zeros((len(idx),nb))
    for k,i in enumerate(idx): C[k,f[i]]=1.0; C[k,t[i]]=-1.0
    Bf=b[idx][:,None]*C; Bbus=C.T@Bf
    ns=[i for i in range(nb) if i!=12]
    inv=np.linalg.solve(Bbus[np.ix_(ns,ns)], np.eye(nb-1))
    M=np.zeros((len(idx),nb)); M[:,ns]=Bf[:,ns]@inv
    return M
nz=ng+1
A=[]; ub=[]
M=makeM(list(range(nl)))
const=M@(-load_bus); Ag=M@G; Ad=M@e1
for r in range(nl):
    A.append(np.r_[Ag[r],Ad[r]]); ub.append(normal[r]-const[r])
    A.append(np.r_[-Ag[r],-Ad[r]]); ub.append(normal[r]+const[r])
for k,idx in conts:
    Mc=makeM(idx); c=Mc@(-load_bus); Ag=Mc@G; Ad=Mc@e1
    for jj,r in enumerate(idx):
        A.append(np.r_[Ag[jj],Ad[jj]]); ub.append(emer[r]-c[jj])
        A.append(np.r_[-Ag[jj],-Ad[jj]]); ub.append(emer[r]+c[jj])
A=np.array(A); ub=np.array(ub)
Aeq=np.zeros((1,nz)); Aeq[0,:ng]=1; Aeq[0,ng]=-1
beq=[load_bus.sum()]
cobj=np.zeros(nz); cobj[ng]=-1
bounds=[(0,gmax[j]) for j in range(ng)]+[(0,None)]
r=linprog(cobj,A_ub=A,b_ub=ub,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(r.status, r.message, 'd =', r.x[ng])
np.save('sol.npy', r.x)
print(dict(zip(range(ng),np.round(r.x[:ng],4))))
# find binding constraints
slackv=ub-A@r.x
print('min slack', np.sort(slackv)[:10])
