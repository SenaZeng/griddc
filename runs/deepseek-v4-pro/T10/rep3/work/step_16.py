import numpy as np
import json
d=np.load('coeffs.npz')
C=d['C']; D=d['D']; normal=d['normal']; h=d['h']; L0=float(d['L0']); S=float(d['S']); T=len(h)
sol=np.load('lp_solution.npz')
P=float(sol['P']); x=sol['x']; T=int(sol['T'])
d_v=x[1:1+T]
r_v=x[1+T:1+2*T]
Ccum=x[1+2*T:1+3*T]
Rcum=x[1+3*T:1+4*T]
print('P',P)
print('d range', d_v.min(), d_v.max(), '0.3P',0.3*P)
print('r range', r_v.min(), r_v.max(), '0.15P',0.15*P)
print('total d', d_v.sum(), 'budget',0.001*P*T)
print('total r', r_v.sum(), 'C_T', Ccum[-1], 'R_T', Rcum[-1])
print('C nonneg', Ccum.min(), 'R nonneg', Rcum.min())
# cumulative consistency
print('C consistency max', np.max(np.abs(Ccum - np.cumsum(d_v))))
print('R consistency max', np.max(np.abs(Rcum - np.cumsum(r_v))))
# age constraints
Ct_minus_D=np.zeros(T); Ct_minus_D[6:]=Ccum[:-6]
age=Rcum-Ct_minus_D
print('age min', age.min(), 'age bad count', np.sum(age < -1e-6))
# B = C-R
B=Ccum-Rcum
print('B min', B.min())
# q
q = P - d_v + r_v
print('q range', q.min(), q.max())
# branch flows
flows = C[:,None]*h[None,:] + D[:,None]*q[None,:]
absflows = np.abs(flows)
print('flow shape', flows.shape)
print('max abs flow', absflows.max(), 'normal max', normal.max())
viol = absflows - normal[:,None]
print('max violation', viol.max())
if viol.max()>1e-6:
    idx=np.unravel_index(np.argmax(viol), viol.shape)
    print('worst branch/hour', idx, 'branch', idx[0], 't', idx[1], 'h',h[idx[1]],'q',q[idx[1]],'flow',flows[idx],'limit',normal[idx[0]])
# capacity alpha
alpha=(h*L0+q)/S
print('alpha max', alpha.max(), 'alpha min', alpha.min())
print('alpha>1 count', np.sum(alpha>1+1e-8))
# find hours with nonzero d/r counts
print('d nonzero count', np.sum(d_v>1e-8), 'r nonzero count', np.sum(r_v>1e-8))
print('simultaneous d,r count', np.sum((d_v>1e-8)&(r_v>1e-8)))
# print some deferral events
nz=np.where(d_v>1e-8)[0]
print('first d idx', nz[:50])
print('h at first d', h[nz[:50]])
print('d at first', d_v[nz[:50]])
