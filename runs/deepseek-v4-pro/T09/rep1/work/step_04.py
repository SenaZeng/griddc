import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Gtot = gen_df.p_max_mw.sum()
# aggregate gen max per bus from table
G_bus = gen_df.groupby('bus').p_max_mw.sum()
# background load per bus at h=1
load_bus = net.load.groupby('bus').p_mw.sum()
Lh = load_bus.sum()
print('Lh', Lh, 'Gtot', Gtot)
# Build scenario helper: set loads, gens, sgens, ext_grid_0 as new gen
def scenario(h=1.0, dc=0.0):
    n = net.deepcopy()
    # set loads p_mw, q=0
    for idx in n.load.index:
        bus = n.load.at[idx,'bus']
        # scale each load individually same h, but use bus aggregation okay
        n.load.at[idx,'p_mw'] = n.load.at[idx,'p_mw'] * h
        n.load.at[idx,'q_mvar'] = 0.0
    total_demand = Lh*h + dc
    # set gen/sgen according to table
    # existing gens count 10 corresponding gen_0..gen_9? Need map by original order maybe.
    # gen table has gen_0..gen_9 at bus 0,1,6,13,14,15,17,20,21,22. net.gen rows match.
    # We'll set each existing gen p_mw according to its max from generators.csv by gen_id? Easier: create per bus.
    # But existing net.gen has p_mw; we can set gen p_mw = original max? Actually dispatch = p_max_i * total_demand/Gtot. Need per unit, not aggregated for line flows? Same bus aggregated is enough for net injection, so we can set bus aggregate dispatch minus load.
    # For pandapower, we can set each element arbitrarily as long as bus aggregate correct. We'll set all existing gen/sgen to zero and create new sgens at buses with G_bus dispatch.
    # But easier: set each existing element p_mw = max_i * total_demand/Gtot. Need match generator table per row.
    # However net.gen rows correspond to gen_0..gen_9 with max same? Let's verify.
    # We'll use create injection at each bus: remove all gen/sgen p_mw? Set them zero then add gen per bus? 
    # We can set all existing gen/sgen p_mw = 0, then add a gen at each G_bus with p=G_bus*D/Gtot. But existing ext_grid slack must be kept.
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw'] = 0.0
        n.gen.at[idx,'vm_pu'] = 1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw'] = 0.0
        n.sgen.at[idx,'q_mvar'] = 0.0
    # existing ext_grid slack: set vm only; p_mw not used. But maybe net.ext_grid has p_mw? set 0.
    n.ext_grid.at[0,'vm_pu']=1.0
    # add gen for G_bus dispatch
    for bus, gmax in G_bus.items():
        pp.create_gen(n, bus, p_mw=gmax*total_demand/Gtot, max_p_mw=gmax, min_p_mw=0, vm_pu=1.0, slack=False)
    return n

n1 = scenario(1.0, 0.0)
pp.rundcpp(n1, init='flat')
print('ext_grid res', n1.res_ext_grid)
print('line flows first', n1.res_line[['p_from_mw','p_to_mw']].head())
print('trafo flows', n1.res_trafo[['p_hv_mw','p_lv_mw']])
print('load total', n1.res_load.p_mw.sum() if hasattr(n1.res_load,'p_mw') else n1.load.p_mw.sum())
