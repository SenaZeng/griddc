import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
lp_prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
P = task['P']; T = task['hours']; phi=task['phi']; rho=task['rho']; D=task['D']; dcbus=task['bus']
nb = len(net.bus)
h = lp_prof.h.values

load_b = np.zeros(nb)
for _,row in net.load.iterrows():
    load_b[int(row.bus)] += row.p_mw
Ltot = load_b.sum()
pmax_b = np.zeros(nb)
for _,row in gens.iterrows():
    pmax_b[int(row.bus)] += row.p_max_mw
alpha = pmax_b / pmax_b.sum()
u = alpha*Ltot - load_b
v = alpha.copy(); v[dcbus] -= 1.0
print('Ltot', Ltot, 'total pmax', pmax_b.sum(), 'u sum', u.sum(), 'v sum', v.sum())

dat = np.load('sens.npz')
S0 = dat['S0']; conn = dat['conn']
N = limits.normal_mw.values; E = limits.emergency_mw.values
nl = len(N)

a0 = S0@u; b0 = S0@v
# per-hour bounds on x
xlo = np.full(T, 0.7*P); xhi = np.full(T, 1.15*P)
xlo = np.maximum(xlo, 0.0)
def tighten(a,b,lim,xlo,xhi,h):
    # |a*h + b*x| <= lim for all hours
    ah = a[:,None]*h[None,:]
    with np.errstate(divide='ignore', invalid='ignore'):
        ub = (lim[:,None]-ah)/b[:,None]
        lb = (-lim[:,None]-ah)/b[:,None]
    pos = b>1e-12; neg = b<-1e-12; zero=~(pos|neg)
    # check zero-b rows
    if np.any(zero):
        viol = np.abs(ah[zero])>lim[zero,None]+1e-9
        if viol.any(): print('INFEASIBLE fixed flow', np.where(zero)[0], viol.sum())
    xhi2 = np.where(pos[:,None], ub, np.where(neg[:,None], lb, np.inf)).min(axis=0)
    xlo2 = np.where(pos[:,None], lb, np.where(neg[:,None], ub, -np.inf)).max(axis=0)
    return np.maximum(xlo,xlo2), np.minimum(xhi,xhi2)

xlo,xhi = tighten(a0,b0,N,xlo,xhi,h)
ncon=0
for j in range(nl):
    if not conn[j]: continue
    Sk = dat[f'S_{j}']
    ak = Sk@u; bk = Sk@v
    # exclude outaged branch j itself
    mask = np.ones(nl,bool); mask[j]=False
    xlo,xhi = tighten(ak[mask],bk[mask],E[mask],xlo,xhi,h)
    ncon+=1
print('contingencies used', ncon)
print('xlo range', xlo.min(), xlo.max(), 'xhi range', xhi.min(), xhi.max())
bad = xlo > xhi + 1e-9
print('hours with empty interval:', np.where(bad)[0])
np.savez('bounds.npz', xlo=xlo, xhi=xhi, h=h, u=u, v=v)