import pandapower as pp, pandas as pd, numpy as np

def build_net(x, trafo_model='t'):
    net = pp.from_json('network.json')
    gen_df = pd.read_csv('generators.csv')
    total_max = gen_df.p_max_mw.sum()
    total_load = net.load.p_mw.sum() + x
    # clear gen, sgen, ext_grid, poly_cost
    net.gen = net.gen.iloc[0:0]
    net.sgen = net.sgen.iloc[0:0]
    net.ext_grid = net.ext_grid.iloc[0:0]
    net.poly_cost = net.poly_cost.iloc[0:0]
    # set load: existing h=1; add x at bus1
    net.load.loc[net.load.bus==1, 'p_mw'] += x  # but if multiple loads at bus1? There is one load at bus1 maybe plus? We'll see. Better add.
    # Actually original load has bus 1 one entry. We add x to it.
    # add sgens
    for _, r in gen_df.iterrows():
        pp.create_sgen(net, r.bus, p_mw=r.p_max_mw * total_load / total_max, q_mvar=0, name=r.gen_id, controllable=False)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0, min_p_mw=0, max_p_mw=0, slack_weight=1.0, in_service=True)
    return net

for tm in ['t','pi']:
    net=build_net(0, tm)
    pp.rundcpp(net, trafo_model=tm, check_connectivity=False, init='flat')
    print('tm', tm)
    print('line0', net.res_line.p_from_mw.iloc[0])
    print('trafo0', net.res_trafo.p_hv_mw.iloc[0])
    print('sum line p_from first 5', net.res_line.p_from_mw.head().to_list())
