import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, csr_matrix

d = np.load('coef.npz'); A=d['A']; B=d['B']
m = json.load(open('meta.json')); meta=m['meta']; branches=m['branches']
lp = pd.read_csv('load_profile.csv'); hvals=lp['h'].values
T=len(hvals); P=157.3; rho=0.15; D=6
normal = np.array([b[2] for b in branches]); emerg = np.array([b[3] for b in branches])

lo = np.zeros(T); hi = np.full(T, np.inf)
infeas = []
for t in range(T):
    h = hvals[t]
    L, H = 0.0, np.inf
    for s,(name,typ,idx) in enumerate(meta):
        lim = normal if name=='base' else emerg
        mask = np.ones(len(branches), bool)
        if typ is not None:
            j=[k for k,(t2,i2,_,_) in enumerate(branches) if t2==typ and i2==idx][0]
            mask[j]=False
        a = A[s]*h; b = B[s]
        # b ~ 0 rows
        zero = np.abs(b)<1e-12
        if np.any((np.abs(a)>lim+1e-9) & zero & mask):
            infeas.append((t,name))
        nz = (~zero)&mask
        l1 = (-lim[nz]-a[nz])/b[nz]; l2=(lim[nz]-a[nz])/b[nz]
        lows = np.minimum(l1,l2); highs=np.maximum(l1,l2)
        L = max(L, lows.max()); H = min(H, highs.min())
    lo[t]=L; hi[t]=H
print('infeasible fixed rows:', infeas[:5], 'count', len(infeas))
print('hours with lo>hi:', np.sum(lo>hi+1e-9))
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
np.savez('bounds.npz', lo=lo, hi=hi)

# LP: z = [d(T), r(T), phi]
n = 2*T+1
rows=[]; rhs=[]
Aub = lil_matrix((0,n))
def addrow(coefs, b):
    global Aub, rhs
    r = lil_matrix((1,n))
    for i,v in coefs: r[0,i]=v
    Aub = vstack([Aub, r]); rhs.append(b)

for t in range(T):
    # d_t - r_t <= P - lo_t
    addrow([(t,1.0),(T+t,-1.0)], P-lo[t])
    # -d_t + r_t <= hi_t - P
    addrow([(t,-1.0),(T+t,1.0)], hi[t]-P)
    # d_t - P*phi <= 0
    addrow([(t,1.0),(2*T,-P)], 0.0)
for t in range(T):
    # R(t)-C(t) <= 0
    addrow([(s,-1.0) for s in range(t+1)]+[(T+s,1.0) for s in range(t+1)], 0.0)
    # C(t-6)-R(t) <= 0
    k = t+1-D
    if k>0:
        addrow([(s,1.0) for s in range(k)]+[(T+s,-1.0) for s in range(t+1)], 0.0)
Aeq = lil_matrix((1,n))
for s in range(T): Aeq[0,s]=-1.0; Aeq[0,T+s]=1.0
c = np.zeros(n); c[-1]=1.0
bounds = [(0,None)]*T + [(0,rho*P)]*T + [(0,1.0)]
res = linprog(c, A_ub=csr_matrix(Aub), b_ub=np.array(rhs), A_eq=csr_matrix(Aeq), b_eq=[0.0],
              bounds=bounds, method='highs')
print(res.status, res.message)
phi = res.x[-1]
print('phi =', phi)
dv = res.x[:T]; rv = res.x[T:2*T]
x = P - dv + rv
print('x range', x.min(), x.max())
print('max interval violation:', np.max(np.maximum(lo-x, x-hi)))
C=np.cumsum(dv); R=np.cumsum(rv)
print('R<=C viol:', np.max(R-C), 'R>=C(t-6) viol:', max(np.max(np.concatenate([[0]*D, C[:-D]])-R),0))
print('terminal backlog:', C[-1]-R[-1])
json.dump({'phi':float(phi)}, open('phi_result.json','w'))
np.savez('schedule.npz', d=dv, r=rv, x=x)