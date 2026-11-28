import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_by_bus = net.load.groupby('bus').p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
non_ext = gens[gens.gen_id!='ext_grid_0'].reset_index(drop=True)
ext_max = float(gens.loc[gens.gen_id=='ext_grid_0','p_max_mw'].iloc[0])
print('P_non_ext', non_ext.p_max_mw.sum(), 'P_ext', ext_max, 'Ptot', Pmax_total)
print('gen rows', len(net.gen), 'sgen rows', len(net.sgen))
print('non_ext len', len(non_ext))

def set_original_scenario(net, h, y):
    L0 = load_by_bus.sum()
    total_load = h*L0 + y
    for idx in net.load.index:
        b = int(net.load.at[idx,'bus'])
        p = h * load_by_bus.get(b,0.0)
        if b == 6:
            p += y
        net.load.at[idx,'p_mw'] = p
    # gen rows are gen_0..gen_9
    for i, idx in enumerate(net.gen.index):
        pmax = non_ext.iloc[i]['p_max_mw']
        net.gen.at[idx,'p_mw'] = pmax * total_load / Pmax_total
    sgen_df = non_ext[non_ext.gen_id.str.startswith('sgen')].reset_index(drop=True)
    for i, idx in enumerate(net.sgen.index):
        pmax = sgen_df.iloc[i]['p_max_mw']
        net.sgen.at[idx,'p_mw'] = pmax * total_load / Pmax_total

set_original_scenario(net,1.0,0.0)
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
line_orig_10 = net.res_line['p_from_mw'].values.copy()
trafo_orig_10 = net.res_trafo['p_hv_mw'].values.copy()
print('res_ext p h=1', net.res_ext_grid['p_mw'].values, 'expected ext', ext_max*(load_by_bus.sum())/Pmax_total)
print('balance', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(), net.load.p_mw.sum())

set_original_scenario(net,0.0,1.0)
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
line_orig_01 = net.res_line['p_from_mw'].values.copy()
trafo_orig_01 = net.res_trafo['p_hv_mw'].values.copy()
print('res_ext p y=1', net.res_ext_grid['p_mw'].values, 'expected', ext_max*1.0/Pmax_total)
print('balance', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(), net.load.p_mw.sum())

d=np.load('/work/coeff.npz')
A=d['A']; B=d['B']
A_orig=np.concatenate([line_orig_10, trafo_orig_10])
B_orig=np.concatenate([line_orig_01, trafo_orig_01])
print('diff A max', np.max(np.abs(A-A_orig)))
print('diff B max', np.max(np.abs(B-B_orig)))
inds=np.where((np.abs(A-A_orig)>1e-8)|(np.abs(B-B_orig)>1e-8))[0]
print('diff count', len(inds))
for i in inds[:20]:
    print(i, 'A fake/orig', A[i], A_orig[i], 'B fake/orig', B[i], B_orig[i])
# save orig coeff if diff exists
np.savez('/work/coeff_orig.npz', A=A_orig, B=B_orig, L0=load_by_bus.sum())
print('saved orig')
