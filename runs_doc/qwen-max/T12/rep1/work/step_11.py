import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
d=np.load('intervals.npz'); lo,hi=d['lo'],d['hi']
P=157.3; T=len(lo); D=6; beta=0.15

def solve(fix_alpha=None):
    xidx={}; nv=1+T
    for t in range(T):
        for s in range(t,min(t+D,T-1)+1):
            xidx[(t,s)]=nv; nv+=1
    rows=[];cols=[];vals=[];bub=[]
    def add(ent,b):
        r=len(bub)
        for c,v in ent: rows.append(r);cols.append(c);vals.append(v)
        bub.append(b)
    er=[];ec=[];ev=[];beq=[]
    for t in range(T):
        add([(1+t,1.0),(0,-P)],0.0)
        ent=[(1+t,1.0)]+[(xidx[(t,s)],-1.0) for s in range(t,min(t+D,T-1)+1)]
        r=len(beq)
        for c,v in ent: er.append(r);ec.append(c);ev.append(v)
        beq.append(0.0)
    for s in range(T):
        xs=[(xidx[(t,s)],1.0) for t in range(max(0,s-D),s+1)]
        add(xs,beta*P)
        add([(1+s,-1.0)]+xs,hi[s]-P)
        add([(1+s,1.0)]+[(c,-v) for c,v in xs],P-lo[s])
    A=csr_matrix((vals,(rows,cols)),shape=(len(bub),nv))
    Ae=csr_matrix((ev,(er,ec)),shape=(len(beq),nv))
    c=np.zeros(nv); c[0]=1
    bounds=[(0,1)]+[(0,None)]*(nv-1)
    if fix_alpha is not None:
        bounds[0]=(fix_alpha,fix_alpha); c[:]=0
    return linprog(c,A_ub=A,b_ub=np.array(bub),A_eq=Ae,b_eq=np.array(beq),bounds=bounds,method='highs')

alpha=float(np.load('lp_solution.npz')['alpha'])
r1=solve(alpha-1e-5)
print('at alpha-1e-5 status:',r1.status,r1.message)
r2=solve(alpha+1e-5)
print('at alpha+1e-5 status:',r2.status)
ans={"value": round(alpha,6)}
print(ans)
json.dump(ans, open('answer.json','w'))
print(open('answer.json').read())