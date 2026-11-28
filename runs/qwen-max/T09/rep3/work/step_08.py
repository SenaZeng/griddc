script = '''# T09 solver: max data-center rated power P under DC flow limits (rule A dispatch)
import numpy as np, pandas as pd, pandapower as pp, json
from scipy import sparse
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv').sort_values('hour')['h'].to_numpy(); T = len(h)
nb = len(net.bus)
load_base = np.zeros(nb)
for _, r in net.load.iterrows(): load_base[int(r.bus)] += r.p_mw
cap_bus = np.zeros(nb)
for _, r in gens.iterrows(): cap_bus[int(r.bus)] += r.p_max_mw
share = cap_bus / cap_bus.sum(); Ltot = load_base.sum()
# net consumption vectors (linear in h and dc power x)
v_load = load_base - share * Ltot
v_dc = -share.copy(); v_dc[0] += 1.0
net.load['p_mw'] = 0.0; net.load['q_mvar'] = 0.0
net.gen['p_mw'] = 0.0; net.sgen['p_mw'] = 0.0; net.sgen['q_mvar'] = 0.0
branch_ids = list(lim.branch_id); nload0 = len(net.load)
def flows(v):
    for bus in range(nb): pp.create_load(net, bus=bus, p_mw=v[bus], q_mvar=0.0)
    pp.rundcpp(net)
    f = [net.res_line.at[int(bid.split('_')[1]), 'p_from_mw'] if bid.startswith('line')
         else net.res_trafo.at[int(bid.split('_')[1]), 'p_hv_mw'] for bid in branch_ids]
    net.load = net.load.iloc[:nload0]
    return np.array(f)
a = flows(v_load); b = flows(v_dc); L = lim.normal_mw.to_numpy()
# rigid: |a*h + b*P| <= L for all branches/hours
ub = np.inf
for l in range(len(L)):
    for t in range(T):
        ah = a[l]*h[t]
        if b[l] > 1e-12: ub = min(ub, (L[l]-ah)/b[l])
        elif b[l] < -1e-12: ub = min(ub, (-L[l]-ah)/b[l])
rigid = ub
# flexible LP: z = [P, d(1..T), r(1..T)], x_t = P - d_t + r_t
n = 1 + 2*T; rows=[]; cols=[]; vals=[]; rhs=[]
def addrow(e, u):
    r = len(rhs)
    for c, v in e: rows.append(r); cols.append(c); vals.append(v)
    rhs.append(u)
for l in range(len(L)):
    for t in range(T):
        ah = a[l]*h[t]
        addrow([(0,b[l]),(1+t,-b[l]),(1+T+t,b[l])], L[l]-ah)
        addrow([(0,-b[l]),(1+t,b[l]),(1+T+t,-b[l])], L[l]+ah)
for t in range(T):
    addrow([(0,-0.3),(1+t,1.0)], 0.0)
    addrow([(0,-0.15),(1+T+t,1.0)], 0.0)
for t in range(1, T+1):
    addrow([(1+s,-1.0) for s in range(t)] + [(1+T+s,1.0) for s in range(t)], 0.0)  # R(t)<=C(t)
    k = max(0, t-6)
    addrow([(1+s,1.0) for s in range(k)] + [(1+T+s,-1.0) for s in range(t)], 0.0)  # C(t-6)<=R(t)
A = sparse.coo_matrix((vals,(rows,cols)), shape=(len(rhs),n)).tocsr()
Aeq = sparse.coo_matrix(([1.0]*T+[-1.0]*T, ([0]*(2*T), list(range(1,1+2*T)))), shape=(1,n)).tocsr()
res = linprog(np.array([-1.0]+[0.0]*(n-1)), A_ub=A, b_ub=np.array(rhs),
              A_eq=Aeq, b_eq=[0.0], bounds=[(0,None)]*n, method='highs')
assert res.success
json.dump({"value": float(res.x[0]), "rigid_value": float(rigid)}, open('answer.json','w'))
print(res.x[0], rigid)
'''
open('solve.py','w').write(script)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())