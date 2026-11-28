import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_by_bus = net.load.groupby('bus').p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
non_ext = gens[gens.gen_id!='ext_grid_0'].reset_index(drop=True)

def set_scenario(net, h, y):
    total_load = h*load_by_bus.sum() + y
    for idx in net.load.index:
        b = int(net.load.at[idx,'bus'])
        p = h * load_by_bus.get(b,0.0)
        if b==6:
            p += y
        net.load.at[idx,'p_mw'] = p
    for i, idx in enumerate(net.gen.index):
        net.gen.at[idx,'p_mw'] = non_ext.iloc[i]['p_max_mw'] * total_load / Pmax_total
    sgen_df = non_ext[non_ext.gen_id.str.startswith('sgen')].reset_index(drop=True)
    for i, idx in enumerate(net.sgen.index):
        net.sgen.at[idx,'p_mw'] = sgen_df.iloc[i]['p_max_mw'] * total_load / Pmax_total

def get_flows(net, h, y, trafo_model):
    set_scenario(net,h,y)
    pp.rundcpp(net, trafo_model=trafo_model, calculate_voltage_angles=True)
    return np.concatenate([net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values])

for tm in ['t','pi']:
    net2 = pp.from_json('network.json')
    F10=get_flows(net2,1.0,0.0,tm)
    net2 = pp.from_json('network.json')
    F01=get_flows(net2,0.0,1.0,tm)
    print('model', tm)
    print('A first', F10[:5])
    print('A line9', F10[9], 'B line9', F01[9])
    print('A trafo0', F10[33], 'B trafo0', F01[33])
# compare saved coeff_orig (pi) with default t
d=np.load('/work/coeff_orig.npz')
print('saved pi A line9', d['A'][9], 'B', d['B'][9], 'trafo0', d['A'][33], d['B'][33])