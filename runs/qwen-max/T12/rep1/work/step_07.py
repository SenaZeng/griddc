import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

m = np.load('model.npz')
alpha, beta, gamma, out = m['alpha'], m['beta'], m['gamma'], m['out']
normal, emergency, h, P = m['normal'], m['emergency'], m['h'], float(m['P'])
T = len(h); NB = len(normal); NT = len(out)
task = json.load(open('task.json')); rho=task['rho']; D=task['D']

lo = np.zeros(T); hi = np.full(T, np.inf)
infeas = []
for ti in range(T):
    for c in range(NT):
        k_out = out[c]
        lim = normal if k_out==-1 else emergency
        for k in range(NB):
            if k==k_out: continue
            g = gamma[c,k] + beta[c,k]*h[ti]
            a = alpha[c,k]
            L = lim[k]
            if abs(a) < 1e-12:
                if abs(g) > L + 1e-9:
                    infeas.append((ti,c,k,g,L))
                continue
            # -L <= g + a*draw <= L
            b1 = (L - g)/a; b2 = (-L - g)/a
            l,u = min(b1,b2), max(b1,b2)
            if l > lo[ti]: lo[ti]=l
            if u < hi[ti]: hi[ti]=u
print('infeasible fixed cases:', len(infeas))
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
bad = np.where(lo>hi)[0]
print('hours with empty interval:', bad)
print('hours where hi < P:', np.where(hi<P)[0])
print('hours where lo > P:', np.where(lo>P)[0])
np.savez('intervals.npz', lo=lo, hi=hi)
for ti in range(T):
    if hi[ti] < P or lo[ti] > P:
        print(ti+1, 'h=',h[ti], 'lo=',round(lo[ti],3),'hi=',round(hi[ti],3))