import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Gtot = gen_df.p_max_mw.sum()
G_bus = gen_df.groupby('bus').p_max_mw.sum()
load_bus = net.load.groupby('bus').p_mw.sum()
Lh = load_bus.sum()
print('Lh', Lh, 'Gtot', Gtot)

def scenario(h=1.0, dc=0.0):
    n = net.deepcopy()
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = n.load.at[idx,'p_mw'] * h
        n.load.at[idx,'q_mvar'] = 0.0
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw'] = 0.0
        n.gen.at[idx,'vm_pu'] = 1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw'] = 0.0
        n.sgen.at[idx,'q_mvar'] = 0.0
    n.ext_grid.at[0,'vm_pu']=1.0
    # add data center load at bus 0
    if dc != 0.0:
        pp.create_load(n, 0, p_mw=dc, q_mvar=0.0, name='dc')
    total_demand = Lh*h + dc
    for bus, gmax in G_bus.items():
        pp.create_gen(n, bus, p_mw=gmax*total_demand/Gtot, max_p_mw=gmax, min_p_mw=0, vm_pu=1.0, slack=False)
    return n

def flows(n):
    pp.rundcpp(n, init='flat')
    return n.res_line.p_from_mw.values.copy(), n.res_trafo.p_hv_mw.values.copy(), n.res_ext_grid.p_mw.values.copy()

line_a, trafo_a, sl_a = flows(scenario(1.0,0.0))
line_b, trafo_b, sl_b = flows(scenario(0.0,1.0))
print('slack a,b', sl_a, sl_b)
print('line alpha', line_a)
print('line beta corrected', line_b)
print('trafo beta corrected', trafo_b)
np.savez('coeffs.npz', line_a=line_a, line_b=line_b, trafo_a=trafo_a, trafo_b=trafo_b)
