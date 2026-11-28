script = r'''
"""T10 solver: DC power flow sensitivity + LP for flexible data-centre rating."""
import numpy as np, pandas as pd, scipy.sparse as sp, json
from scipy.optimize import linprog
import pandapower as pp

net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim_df = pd.read_csv('limits.csv')
base_load = net0.load.p_mw.values.copy()
Lsum = base_load.sum(); GT = gen.p_max_mw.sum()
cap = dict(zip(gen.gen_id, gen.p_max_mw))

def run(hh, x):
    net = pp.from_json('network.json')
    net.load['p_mw'] = hh*base_load
    ratio = (hh*Lsum + x)/GT
    for i in net.gen.index:  net.gen.at[i,'p_mw']  = cap['gen_%d'%i]*ratio
    for i in net.sgen.index: net.sgen.at[i,'p_mw'] = cap['sgen_%d'%i]*ratio
    pp.create_load(net, bus=6, p_mw=x, q_mvar=0.0)   # data centre at bus 6
    pp.rundcpp(net, trafo_model='t')
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# flow_k(t) = a_k*h(t) + b_k*x(t)  (linearity of DC model in injections)
a = run(1.0, 0.0)          # h=1, x=0
b = run(0.0, 1.0)          # h=0, x=1
lim = lim_df.normal_mw.values
h = pd.read_csv('load_profile.csv').h.values; T = len(h)

# per-hour feasible interval for the data-centre power x(t)
lo = np.zeros(T); hi = np.full(T, np.inf)
for k in range(len(a)):
    if abs(b[k]) < 1e-12:
        continue
    t1 = (-lim[k]-a[k]*h)/b[k]; t2 = (lim[k]-a[k]*h)/b[k]
    lo = np.maximum(lo, np.minimum(t1,t2)); hi = np.minimum(hi, np.maximum(t1,t2))
hi = np.minimum(hi, GT - h*Lsum)     # total generation <= sum of p_max (rule A needs S/GT<=1)
rigid = hi.min()

# flexible: max P  s.t. x(t)=P-d(t)+r(t), 0<=d<=0.3P, 0<=r<=0.15P,
#                   R(t)<=C(t), R(t)>=C(t-6), R(T)=C(T), sum d<=0.001*P*T
def solve(hi, lo, T, eps=0.001, phi=0.3, rho=0.15, D=6):
    iD,iR,iE,iP = 0, T, 2*T, 3*T; nv = 3*T+1
    # e(t)=C(t)-R(t): e(t)-e(t-1)-d(t)+r(t)=0 ; e(T)=0
    er,ec,ev = [],[],[]
    for t in range(T):
        er += [t,t,t]; ec += [iE+t, iD+t, iR+t]; ev += [1.,-1.,1.]
        if t: er.append(t); ec.append(iE+t-1); ev.append(-1.)
    er.append(T); ec.append(iE+T-1); ev.append(1.)
    A_eq = sp.coo_matrix((ev,(er,ec)), shape=(T+1,nv)).tocsr(); b_eq = np.zeros(T+1)
    ur,uc,uv,rhs = [],[],[],[]; row = 0
    for t in range(T):    # P-d+r<=hi
        ur += [row]*3; uc += [iP,iD+t,iR+t]; uv += [1.,-1.,1.]; rhs.append(hi[t]); row+=1
    for t in range(T):    # d-r-P<=-lo
        ur += [row]*3; uc += [iD+t,iR+t,iP]; uv += [1.,-1.,-1.]; rhs.append(-lo[t]); row+=1
    for t in range(D-1,T):# R(t)>=C(t-D) -> e(t)<=sum_{s=t-D+1..t} d(s)
        ur.append(row); uc.append(iE+t); uv.append(1.)
        for s in range(t-D+1,t+1):
            ur.append(row); uc.append(iD+s); uv.append(-1.)
        rhs.append(0.); row+=1
    for t in range(T):    # sum d
        ur.append(row); uc.append(iD+t); uv.append(1.)
    ur.append(row); uc.append(iP); uv.append(-eps*T); rhs.append(0.); row+=1
    for t in range(T):
        ur += [row,row]; uc += [iD+t,iP]; uv += [1.,-phi]; rhs.append(0.); row+=1
    for t in range(T):
        ur += [row,row]; uc += [iR+t,iP]; uv += [1.,-rho]; rhs.append(0.); row+=1
    A_ub = sp.coo_matrix((uv,(ur,uc)), shape=(row,nv)).tocsr()
    c = np.zeros(nv); c[iP] = -1.
    res = linprog(c, A_ub=A_ub, b_ub=np.array(rhs), A_eq=A_eq, b_eq=b_eq,
                  bounds=[(0,None)]*(3*T)+[(0,None)], method='highs')
    return res, -res.fun

res, Pf = solve(hi, lo, T)
print('rigid', rigid, 'flex', Pf, res.status)
json.dump({"value": Pf, "rigid_value": rigid}, open('answer.json','w'))
'''
open('solve.py','w').write(script)
print(open('answer.json').read())
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout[-400:])
print(open('answer.json').read())