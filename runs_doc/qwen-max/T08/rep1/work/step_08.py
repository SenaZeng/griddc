# Consolidated, self-contained solver script saved as solve.py
script = '''
import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
net0 = pp.from_json('network.json')
base_load = net0.load.p_mw.values.copy(); C = gens.p_max_mw.sum()
T = 24; DC_BUS = 22; F = lim.normal_mw.values
alpha, beta, D = 0.30, 0.15, 4   # flex agreement annex

def set_dispatch(net, total):
    for _, row in gens.iterrows():
        gid = row.gen_id; pw = row.p_max_mw / C * total
        if gid.startswith('sgen'): net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = pw
        elif gid.startswith('gen'): net.gen.at[int(gid.split('_')[1]), 'p_mw'] = pw

def flows(net):
    out = []
    for bid in lim.branch_id:
        typ, idx = bid.split('_'); idx = int(idx)
        out.append(net.res_line.at[idx,'p_from_mw'] if typ=='line' else net.res_trafo.at[idx,'p_hv_mw'])
    return np.array(out)

# Security level 2 -> only normal limits (grid code 4.4). Proportional dispatch (3.1).
# Flow_k(t) = A[t,k] + b[k]*p  (DC load p at bus 22, gens share total load proportionally)
A = np.zeros((T, len(lim))); B = np.zeros((T, len(lim))); Ltot = np.zeros(T)
for t in range(T):
    lam = prof.h.values[t]; Lt = lam*base_load.sum(); Ltot[t] = Lt
    for pv, store in [(0.0, A), (1.0, B)]:
        net = pp.from_json('network.json'); net.load.p_mw = base_load*lam
        if pv > 0: pp.create_load(net, bus=DC_BUS, p_mw=pv)
        set_dispatch(net, Lt+pv); pp.rundcpp(net); store[t] = flows(net)
b = (B-A)[0]

lo = np.zeros(T); hi = np.full(T, np.inf)
for t in range(T):
    l, h = 0.0, C - Ltot[t]
    for k in range(len(lim)):
        a, bk, fk = A[t,k], b[k], F[k]
        if abs(bk) < 1e-12:
            if abs(a) > fk + 1e-9: l = np.inf
        else:
            x1, x2 = (-fk-a)/bk, (fk-a)/bk
            l = max(l, min(x1,x2)); h = min(h, max(x1,x2))
    lo[t], hi[t] = l, h
rigid = float(hi.min())   # constant power feasible for all hours

# Flexible LP: vars [P, d_1..d_T, r_1..r_T]; p_t = P - d_t + r_t
n = 1+2*T; c = np.zeros(n); c[0] = -1
rows = []; rhs = []
def add(r, v): rows.append(r); rhs.append(v)
for t in range(T):
    r = np.zeros(n); r[0]=1; r[1+t]=-1; r[1+T+t]=1; add(r, hi[t])
    r = np.zeros(n); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; add(r, -lo[t])
    r = np.zeros(n); r[1+t]=1; r[0]=-alpha; add(r, 0)
    r = np.zeros(n); r[1+T+t]=1; r[0]=-beta; add(r, 0)
    r = np.zeros(n); r[1:2+t]=-1; r[1+T:2+T+t]=1; add(r, 0)          # no early catch-up
    e = min(t+D, T-1)
    r = np.zeros(n); r[1:2+t]=1; r[1+T:2+T+e]=-1; add(r, 0)          # deadline t+D (FIFO)
Aeq = np.zeros((1,n)); Aeq[0,1:1+T]=1; Aeq[0,1+T:]=-1                # no backlog at end
res = linprog(c, A_ub=np.array(rows), b_ub=np.array(rhs), A_eq=Aeq, b_eq=[0],
              bounds=[(0,None)]*n, method='highs')
assert res.status == 0
P = float(res.x[0])
json.dump({"value": round(P,4), "rigid_value": round(rigid,4)}, open('answer.json','w'))
print(P, rigid)
'''
open('solve.py','w').write(script)
import subprocess
print(subprocess.run(['python','solve.py'], capture_output=True, text=True).stdout)
print(open('answer.json').read())