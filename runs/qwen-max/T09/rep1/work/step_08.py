# Consolidated solution script (also kept as step records)
code = '''
import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv').sort_values('hour').h.values
T = len(h)
load0 = np.zeros(len(net.bus))
for _, r in net.load.iterrows(): load0[int(r.bus)] += r.p_mw
L0 = load0.sum(); Ptot = gens.p_max_mw.sum()

def set_dispatch(total):
    for _, r in gens.iterrows():
        gid = r.gen_id; p = r.p_max_mw*total/Ptot
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw'] = p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw'] = p

def flows():
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

base_load = net.load.p_mw.copy()
net.load.p_mw = 0.0; set_dispatch(0.0); f0 = flows()          # ~0
net.load.p_mw = base_load; set_dispatch(L0); A = flows()-f0    # h=1, x=0
pp.create_load(net, bus=0, p_mw=1.0)
net.load.p_mw = 0.0; net.load.at[len(net.load)-1,'p_mw'] = 1.0
set_dispatch(1.0); B = flows()-f0                              # h=0, x=1
lim_map = limits.set_index('branch_id')
lim = np.array([lim_map.at[f'line_{i}','normal_mw'] for i in net.line.index] +
               [lim_map.at[f'trafo_{i}','normal_mw'] for i in net.trafo.index])

# rigid: |h*A + P*B| <= lim for all t,b
Pr = np.inf
for t in range(T):
    for b in range(len(lim)):
        c = h[t]*A[b]; Bb = B[b]
        if abs(Bb) < 1e-12: continue
        hi = max((lim[b]-c)/Bb, (-lim[b]-c)/Bb)
        Pr = min(Pr, hi)
Pr = max(Pr, 0.0)

# flexible LP: vars [P, d(T), r(T)], x_t = P - d_t + r_t
n = 1+2*T
iD = lambda t: 1+t; iR = lambda t: 1+T+t
rows=[]; cols=[]; vals=[]; ub=[]
def add(e, rhs):
    r = len(ub)
    for c,v in e: rows.append(r); cols.append(c); vals.append(v)
    ub.append(rhs)
for t in range(T):
    for b in range(len(lim)):
        Bb=B[b]; c=h[t]*A[b]
        add([(0,Bb),(iD(t),-Bb),(iR(t),Bb)], lim[b]-c)
        add([(0,-Bb),(iD(t),Bb),(iR(t),-Bb)], lim[b]+c)
for t in range(T):
    add([(iD(t),1),(0,-0.3)], 0.0)
    add([(iR(t),1),(0,-0.15)], 0.0)
    add([(0,-1),(iD(t),1),(iR(t),-1)], 0.0)          # x_t >= 0
for t in range(T):                                    # R(t) <= C(t)
    add([(iR(s),1) for s in range(t+1)]+[(iD(s),-1) for s in range(t+1)], 0.0)
for t in range(6,T):                                  # C(t-6) <= R(t)
    add([(iD(s),1) for s in range(t-5)]+[(iR(s),-1) for s in range(t+1)], 0.0)
Aub = csr_matrix((vals,(rows,cols)), shape=(len(ub),n))
ae = [(iR(s),1) for s in range(T)]+[(iD(s),-1) for s in range(T)]
Aeq = csr_matrix(([v for _,v in ae],([0]*len(ae),[c for c,_ in ae])), shape=(1,n))
cobj = np.zeros(n); cobj[0] = -1
res = linprog(cobj, A_ub=Aub, b_ub=np.array(ub), A_eq=Aeq, b_eq=[0.0],
              bounds=[(0,None)]*n, method='highs')
assert res.success
json.dump({'value': float(res.x[0]), 'rigid_value': float(Pr)}, open('answer.json','w'))
print(res.x[0], Pr)
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'], capture_output=True, text=True).stdout)
print(open('answer.json').read())