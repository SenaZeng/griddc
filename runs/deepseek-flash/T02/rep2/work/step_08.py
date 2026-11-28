import pandapower as pp, numpy as np, pandas as pd, copy
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
nb=len(net.bus)

def clean(net):
    n=copy.deepcopy(net)
    n.load.drop(n.load.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.shunt.drop(n.shunt.index, inplace=True)
    n.ext_grid['min_p_mw']=-1e9
    n.ext_grid['max_p_mw']=1e9
    return n

def branch_flows(net):
    pp.rundcpp(net)
    fl = list(net.res_line.p_from_mw.values)
    ft = list(net.res_trafo.p_hv_mw.values)
    return np.array(fl+ft)

# map branch id to result position
branch_ids=[]
for i in net.line.index: branch_ids.append(f'line_{i}')
for i in net.trafo.index: branch_ids.append(f'trafo_{i}')
limits = limits.set_index('branch_id').loc[branch_ids].reset_index()
print(len(branch_ids), branch_ids)

# base: actual loads, no gens
n0=clean(net)
for _,r in net.load.iterrows():
    pp.create_load(n0, bus=int(r.bus), p_mw=float(r.p_mw))
F0 = branch_flows(n0)
print('F0', np.round(F0,3))

# PTDF columns
PTDF=np.zeros((len(branch_ids), nb))
for b in range(nb):
    n=clean(net)
    pp.create_sgen(n, bus=b, p_mw=1.0)
    PTDF[:,b]=branch_flows(n)
print('PTDF12 max', np.abs(PTDF[:,12]).max())
np.save('F0.npy',F0); np.save('PTDF.npy',PTDF)
print(limits.head())
