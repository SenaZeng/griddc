import pandapower as pp, pandas as pd, numpy as np
import json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_by_bus = net.load.groupby('bus').p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
# separate ext and non-ext
ext_gens = gens[gens.gen_id=='ext_grid_0']
non_ext = gens[gens.gen_id!='ext_grid_0']
P_non_ext = non_ext.p_max_mw.sum()
print('P_non_ext', P_non_ext, 'P_ext', ext_gens.p_max_mw.sum(), 'Ptot', Pmax_total)

# Map original net gen and sgen names? Original net gen index corresponds gen_0..gen_9? Let's inspect names maybe.
print(net.gen[['name','bus','p_mw']].to_string())
print(net.sgen[['name','bus','p_mw']].to_string())
print(net.ext_grid[['name','bus','p_mw']].to_string())

# We'll set by index: for each row in net.gen and net.sgen, match CSV by name if possible, else use row index order.
# But original names maybe none. Print columns.
print('gen columns', net.gen.columns.tolist())
print('sgen columns', net.sgen.columns.tolist())
print('ext columns', net.ext_grid.columns.tolist())

# create a mapping based on order: net.gen rows order likely gen_0..gen_9; net.sgen rows sgen_0..sgen_21 as in CSV.
def set_original_scenario(net, h, y):
    L0 = load_by_bus.sum()
    total_load = h*L0 + y
    # loads: set net.load p_mw for each row according to bus load + datacenter bus6
    for idx in net.load.index:
        b = int(net.load.at[idx,'bus'])
        p = h * load_by_bus.get(b,0.0)
        if b == 6:
            p += y
        net.load.at[idx,'p_mw'] = p
    # gen rows correspond first 10 non-ext gens? CSV gen_0..gen_9, all non-ext
    for i, idx in enumerate(net.gen.index):
        pmax = non_ext.iloc[i]['p_max_mw']  # assumes order matches
        net.gen.at[idx,'p_mw'] = pmax * total_load / Pmax_total
    # sgen rows correspond sgen_0..sgen_21
    sgen_df = non_ext[non_ext.gen_id.str.startswith('sgen')].reset_index(drop=True)
    for i, idx in enumerate(net.sgen.index):
        pmax = sgen_df.iloc[i]['p_max_mw']
        net.sgen.at[idx,'p_mw'] = pmax * total_load / Pmax_total
    # ext_grid p_mw maybe set to 0 or its share; let's set to share and see if respected
    net.ext_grid.at[0,'p_mw'] = ext_gens.p_max_mw.iloc[0] * total_load / Pmax_total

# set scenario h=1 y=0
set_original_scenario(net,1.0,0.0)
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
line_orig_10 = net.res_line['p_from_mw'].values.copy()
trafo_orig_10 = net.res_trafo['p_hv_mw'].values.copy()
print('res_ext p', net.res_ext_grid['p_mw'].values)
print('total gen+ext', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(), 'total load', net.load.p_mw.sum())
# load with h=0 y=1
set_original_scenario(net,0.0,1.0)
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
line_orig_01 = net.res_line['p_from_mw'].values.copy()
trafo_orig_01 = net.res_trafo['p_hv_mw'].values.copy()
print('res_ext p y=1', net.res_ext_grid['p_mw'].values)
print('total gen+ext', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(), 'total load', net.load.p_mw.sum())

# Compare with fake saved
d=np.load('/work/coeff.npz')
A=d['A']; B=d['B']
A_orig=np.concatenate([line_orig_10, trafo_orig_10])
B_orig=np.concatenate([line_orig_01, trafo_orig_01])
print('diff A max', np.max(np.abs(A-A_orig)))
print('diff B max', np.max(np.abs(B-B_orig)))
print('A diff nonzero indices', np.where(np.abs(A-A_orig)>1e-9)[0])
print('B diff nonzero indices', np.where(np.abs(B-B_orig)>1e-9)[0])
# Print a few differences
for i in range(len(A)):
    if abs(A[i]-A_orig[i])>1e-9 or abs(B[i]-B_orig[i])>1e-9:
        print(i, 'A fake/orig', A[i], A_orig[i], 'B fake/orig', B[i], B_orig[i])