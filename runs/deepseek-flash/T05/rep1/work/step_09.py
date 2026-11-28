import pandapower as pp, numpy as np, json, pandas as pd, warnings
from scipy.optimize import linprog
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
nb = len(net0.bus)
br_ids = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
limits = pd.read_csv('limits.csv')
gen = pd.read_csv('generators.csv')
H0 = np.load('H0.npy')

PM = np.zeros(nb); Lb = np.zeros(nb)
for _,r in gen.iterrows(): PM[int(r.bus)] += r.p_max_mw
for _,r in net0.load.iterrows(): Lb[int(r.bus)] += r.p_mw*1.0
S = gen.p_max_mw.sum(); Lsum = Lb.sum()
print('S', S, 'L', Lsum, 'gen headroom', S-Lsum)

# replicate compute_H
slack_bus = 12
def branch_edges(n):
    E = []
    for _,r in n.line.iterrows(): E.append((int(r.from_bus), int(r.to_bus)))
    for _,r in n.trafo.iterrows(): E.append((int(r.hv_bus), int(r.lv_bus)))
    return E
def flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
def setup_net(out_idx=None):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True); n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True); n.shunt.drop(n.shunt.index, inplace=True)
    n.ext_grid.at[n.ext_grid.index[0],'bus'] = slack_bus
    if out_idx is not None:
        if out_idx < len(n.line): n.line.at[out_idx,'in_service'] = False
        else: n.trafo.at[out_idx-len(n.line),'in_service'] = False
    sgen_idx = [pp.create_sgen(n, bus=i, p_mw=0.0) for i in range(nb)]
    load_idx = pp.create_load(n, bus=slack_bus, p_mw=0.0)
    return n, sgen_idx, load_idx
def compute_H(out_idx=None):
    n, sgen_idx, load_idx = setup_net(out_idx)
    H = np.zeros((len(br_ids), nb))
    for i in range(nb):
        n.sgen.loc[sgen_idx,'p_mw']=0.0; n.load.loc[load_idx,'p_mw']=0.0
        if i != slack_bus:
            n.sgen.at[sgen_idx[i],'p_mw']=1.0; n.load.at[load_idx,'p_mw']=1.0
        pp.rundcpp(n)
        H[:,i] = flows(n)
    return H

def coefs(H):
    A = H@PM; B = H@Lb; C = H[:,2]
    f0 = A*(Lsum/S) - B
    f1 = A/S - C
    return f0, f1

# base case
f0, f1 = coefs(H0)
np.savez('base_coefs.npz', f0=f0, f1=f1)
print('base f0 range', f0.min(), f0.max())

# verify with direct pandapower run at D=200
def direct_check(D):
    n = pp.from_json('network.json')
    n.shunt.drop(n.shunt.index, inplace=True)
    ratio = (Lsum+D)/S
    for i,r in gen.iterrows():
        gid = r.gen_id
        if gid.startswith('sgen_'):
            n.sgen.at[int(gid.split('_')[1]),'p_mw'] = r.p_max_mw*ratio
        elif gid.startswith('gen_'):
            n.gen.at[int(gid.split('_')[1]),'p_mw'] = r.p_max_mw*ratio
        else:
            pass
    n.load.p_mw = Lb[[int(b) for b in n.load.bus]].values if False else n.load.p_mw
    n.load.at[n.load.index[2],'p_mw'] += D
    # ext_grid injection: add as negative load at bus 12 equal to its dispatch
    ext = gen[gen.gen_id.str.startswith('ext_grid')]
    e = ext.iloc[0]
    # replace ext_grid with sgen so that it injects dispatch
    bus = int(n.ext_grid.bus.iloc[0]); n.ext_grid.at[n.ext_grid.index[0],'bus']= bus
    pp.create_sgen(n, bus=bus, p_mw=e.p_max_mw*ratio)
    # move slack to a bus with zero residual? keep at bus12; residual should be 0
    pp.rundcpp(n)
    return flows(n), n.res_ext_grid.p_mw.values
for D in [0,200,500]:
    f, peg = direct_check(D)
    fd = f0 + D*f1
    print(D, 'max diff', np.abs(f-fd).max(), 'ext_grid p', peg)
np.savez('gen_arrays.npz', PM=PM, Lb=Lb, S=S, Lsum=Lsum)
