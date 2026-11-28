import pandapower as pp, pandas as pd, numpy as np, networkx as nx

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
Pmax=gen_df.p_max_mw.sum()
print('Pmax_total',Pmax)
bg_load=net0.load.p_mw.sum()
print('bg_load',bg_load)

def build_net(Pdc):
    net=pp.from_json('network.json')
    # deactivate original gen/sgen
    net.gen.in_service=False
    net.sgen.in_service=False
    # original load remains; ensure in_service
    net.load.in_service=True
    # no need adjust reactive? DC ignores.
    # Add data center load at bus 1
    if Pdc!=0:
        pp.create_load(net, 1, p_mw=Pdc, q_mvar=0, name='dc')
    # generation per unit rule A
    total_load=bg_load+Pdc
    alpha=total_load/Pmax
    for _,row in gen_df.iterrows():
        pm=row.p_max_mw*alpha
        if pm>0:
            pp.create_sgen(net, row.bus, p_mw=pm, q_mvar=0, name='unit_'+row.gen_id)
        else:
            pp.create_sgen(net, row.bus, p_mw=0.0, q_mvar=0, name='unit_'+row.gen_id)
    return net

for Pdc in [0,1,100]:
    net=build_net(Pdc)
    pp.rundcpp(net, check_connectivity=False)
    print('Pdc',Pdc,'ext_grid p',net.res_ext_grid.p_mw.values, 'sum sgen',net.sgen.p_mw.sum(),'sum load',net.load.p_mw.sum())
    print('line_0 p_from',net.res_line.p_from_mw.iloc[0], 'trafo_0 p_hv',net.res_trafo.p_hv_mw.iloc[0])
