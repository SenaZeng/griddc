# Consolidated solve script for reproducibility
script = '''
import pandapower as pp, numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv')['h'].values; T = len(h)
total_pmax = gens.p_max_mw.sum(); Ltot = net.load.p_mw.sum()
base_load = net.load.groupby('bus').p_mw.sum()
dc_idx = pp.create_load(net, bus=0, p_mw=0.0, q_mvar=0.0, name='dc')

def run_hour(hval, x):
    tot = hval*Ltot + x
    net.load.p_mw = net.load.bus.map(base_load).fillna(0).values*hval
    net.load.at[dc_idx,'p_mw'] = x
    for _,row in gens.iterrows():
        gid = row.gen_id; out = row.p_max_mw/total_pmax*tot
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw'] = out
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw'] = out
        # ext_grid is the DC slack; its injection equals its rule-A share by balance
    pp.rundcpp(net)
    f = []
    for bid in limits.branch_id:
        kind,i = bid.split('_'); i = int(i)
        f.append(net.res_line.at[i,'p_from_mw'] if kind=='line' else net.res_trafo.at[i,'p_hv_mw'])
    return np.array(f)

# flow = a*h + b*x  (linear DC model, rule A proportional dispatch)
fa = run_hour(1.0, 0.0); fb = run_hour(0.0, 1.0)
lim = limits.normal_mw.values
lo = np.zeros(T); up = np.full(T, np.inf)
for t in range(T):
    ah = fa*h[t]; lows=[0.0]; ups=[]
    for i in range(len(lim)):
        if fb[i] > 1e-12:
            lows.append((-lim[i]-ah[i])/fb[i]); ups.append((lim[i]-ah[i])/fb[i])
        elif fb[i] < -1e-12:
            lows.append((lim[i]-ah[i])/fb[i]); ups.append((-lim[i]-ah[i])/fb[i])
        else:
            assert abs(ah[i]) <= lim[i]+1e-9
    lo[t] = max(lows); up[t] = min(ups)

rigid = up.min()
assert lo.max() <= rigid

# LP: max P, vars [P, d(1..T), r(1..T)]
n = 1+2*T
A = lil_matrix((6*T, n)); ub = np.zeros(6*T); k = 0
for t in range(T):
    A[k,0]=1; A[k,1+t]=-1; A[k,1+T+t]=1; ub[k]=up[t]; k+=1      # x(t) <= up
    A[k,0]=-1; A[k,1+t]=1; A[k,1+T+t]=-1; ub[k]=-lo[t]; k+=1    # x(t) >= lo
    A[k,0]=-0.3; A[k,1+t]=1; k+=1                               # d <= 0.3P
    A[k,0]=-0.15; A[k,1+T+t]=1; k+=1                            # r <= 0.15P
    for s2 in range(t+1): A[k,1+T+s2]=1; A[k,1+s2]=-1
    k+=1                                                        # R(t) <= C(t)
    for s2 in range(max(0,t-5)): A[k,1+s2]=1
    for s2 in range(t+1): A[k,1+T+s2]=-1
    k+=1                                                        # C(t-6) <= R(t)
Aeq = csr_matrix(([-1.0]*T+[1.0]*T, ([0]*2*T, list(range(1,n)))), shape=(1,n))
c = np.zeros(n); c[0] = -1
res = linprog(c, A_ub=csr_matrix(A), b_ub=ub, A_eq=Aeq, b_eq=[0],
              bounds=[(0,None)]*n, method='highs')
assert res.status == 0
P = res.x[0]
json.dump({"value": round(float(P),6), "rigid_value": round(float(rigid),6)},
          open('answer.json','w'))
print("flexible P =", P, " rigid P =", rigid)
'''
open('solve.py','w').write(script)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())