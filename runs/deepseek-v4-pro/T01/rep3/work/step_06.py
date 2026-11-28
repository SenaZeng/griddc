import pandapower as pp, pandas as pd, numpy as np, json

def setup_net(Pdc=0.0):
    net = pp.from_json('network.json')
    gens = pd.read_csv('generators.csv')
    Pbg = net.load.p_mw.sum()
    S = gens.p_max_mw.sum()
    alpha = (Pbg + Pdc)/S
    # set gen/sgen shares
    for idx, row in gens.iterrows():
        gid = row.gen_id
        pmax = row.p_max_mw
        p = pmax*alpha
        if gid.startswith('gen_'):
            i = int(gid.rsplit('_',1)[1])
            net.gen.at[i, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            i = int(gid.rsplit('_',1)[1])
            net.sgen.at[i, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            # ensure ext grid min doesn't cause issue? 
            i = int(gid.rsplit('_',1)[1])
            # net.ext_grid.at[i,'min_p_mw']=0
            pass
    # add data center load at bus 8
    if Pdc != 0:
        # append load
        pp.create_load(net, bus=8, p_mw=Pdc, q_mvar=0, name='dc')
    return net

net0 = setup_net(0)
pp.rundcpp(net0, check_connectivity=False, init='flat')
print('line flows 0:')
print(net0.res_line[['p_from_mw','pl_mw']].head())
net1 = setup_net(100.0)
pp.rundcpp(net1, check_connectivity=False, init='flat')
print('line flows delta at 100:')
print(net1.res_line[['p_from_mw','pl_mw']].head())
print('trafo flows delta:')
print(net1.res_trafo[['p_hv_mw','pl_mw']])
print('limits line count', len(pd.read_csv('limits.csv')))
