import pandapower as pp
import pandas as pd, numpy as np
from scipy.optimize import linprog

# Recover optimal solution using exact formula perhaps
F0_line = np.array([ 5.98113352, -1.7368797, 47.6752898, 28.79749914, 39.93927799,
   -3.98781369, -44.09990086, -22.2668102, -94.03432201, 124.22241189,
  -30.90885214, -13.32083597, -189.09360947, -72.66492342, -144.29967147,
 -167.04733051, -107.14575451, -263.77432342, 37.33744497, -173.70330373,
 -173.70330373, 175.06706602, -231.54143615, 34.39717885, -116.3971351,
 -115.14430105, -57.31110962, -57.31110962, -71.95296058, -71.95296058,
 -134.99936058, -134.99936058, -132.21561085])
# Note F0_line from earlier truncated? Let's load exact from coeffs instead.
coeffs = np.load('coeffs.npz')
F0 = np.concatenate([coeffs['F0_line'], coeffs['F0_trafo']])
s = np.concatenate([coeffs['s_line'], coeffs['s_trafo']])
B = float(coeffs['B']); S = float(coeffs['S'])
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile.h.values.astype(float)
L = limits.normal_mw.values.astype(float)

P = 103.09577864588731
# exact schedule
d = np.zeros(24); r = np.zeros(24)
# compute U values and schedule
F0_line9 = coeffs['F0_line'][9]
s9 = coeffs['s_line'][9]
L9 = L[9]
U17 = (L9 - h[16]*F0_line9)/s9
U18 = (L9 - h[17]*F0_line9)/s9
U19 = (L9 - h[18]*F0_line9)/s9
d[16] = P - U17
d[17] = P - U18
d[18] = P - U19
r[19] = 0.15*P
r[20] = 0.15*P
r[21] = 0.15*P
r[22] = 0.15*P
print('d',d)
print('r',r)
Xdc = P - d + r
print('Xdc',Xdc)

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_p = net.load.p_mw.copy()

def run_B(t):
    ht=h[t-1]; xdc=Xdc[t-1]; X=ht*B+xdc
    n=pp.from_json('network.json')
    for idx in n.load.index: n.load.at[idx,'p_mw']=load_p[idx]*ht
    if xdc !=0: pp.create_load(n,22,p_mw=xdc,q_mvar=0)
    for idx in n.gen.index:
        p=gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].iloc[0]
        n.gen.at[idx,'p_mw']=p/S*X
    for idx in n.sgen.index:
        p=gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].iloc[0]
        n.sgen.at[idx,'p_mw']=p/S*X
    pp.rundcpp(n, trafo_model='pi', init='flat')
    return n

max_viol=0; viol_branch=None; viol_t=None
for t in range(1,25):
    n=run_B(t)
    flows=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    viol=np.abs(flows)-L
    if viol.max()>max_viol:
        max_viol=viol.max(); viol_branch=limits.branch_id[viol.argmax()]; viol_t=t
    if viol.max()>1e-6:
        print('viol',t,limits.branch_id[viol.argmax()], flows[viol.argmax()], L[viol.argmax()])
print('max viol', max_viol, viol_branch, viol_t)
print('ext_grid results first/last:', run_B(17).res_ext_grid.p_mw.values, run_B(20).res_ext_grid.p_mw.values)
# line9 values hours 17-23
for t in range(17,24):
    n=run_B(t); print(t, n.res_line.p_from_mw.values[9], L9)
