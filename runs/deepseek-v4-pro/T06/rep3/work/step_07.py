import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy, warnings
warnings.filterwarnings('ignore')

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits_df=pd.read_csv('limits.csv')
P_bg=net.load.p_mw.sum()
G_total=gen_df.p_max_mw.sum()
print('P_bg,G_total',P_bg,G_total)

# modify limits
limits_df.loc[limits_df.branch_id=='line_17','normal_mw']=460.121
limits_df.loc[limits_df.branch_id=='line_17','emergency_mw']=552.145

# Build mapping gen_id -> table/index
# add dummy ext_grid at bus16 and gen at bus12 for ext_grid_0
orig_ext=net.ext_grid.copy()
net.ext_grid.at[0,'in_service']=False
# add dummy slack at bus 16 (bus with no injection)
pp.create_ext_grid(net, bus=16, vm_pu=1.0, p_mw=0.0, min_p_mw=-1e9, max_p_mw=1e9, name='dummy_slack')
# add gen for ext_grid_0 at bus12
pp.create_gen(net, bus=12, p_mw=0.0, max_p_mw=197.0, min_p_mw=0.0, name='ext_grid_as_gen')
print('ext_grids', net.ext_grid)
print('last gens', net.gen.tail(3))

# function to set scenario x
def set_scenario(net, x, gen_df=gen_df, P_bg=P_bg, G_total=G_total):
    ratio=(P_bg+x)/G_total
    # set gen for each gen row
    for _,row in gen_df[gen_df.gen_id.str.startswith('gen_')].iterrows():
        idx=int(row.gen_id.split('_')[1])
        net.gen.at[idx,'p_mw']=row.p_max_mw*ratio
    for _,row in gen_df[gen_df.gen_id.str.startswith('sgen_')].iterrows():
        idx=int(row.gen_id.split('_')[1])
        net.sgen.at[idx,'p_mw']=row.p_max_mw*ratio
    # ext_grid as gen
    erow=gen_df[gen_df.gen_id.str.startswith('ext_grid_')].iloc[0]
    net.gen.loc[net.gen.name=='ext_grid_as_gen','p_mw']=erow.p_max_mw*ratio
    # loads
    for lidx,load in net.load.iterrows():
        bus=load.bus
        net.load.at[lidx,'p_mw']=load.p_mw + (x if bus==13 else 0.0)
    return net

# Note: this load accumulation uses original load values; if called twice will double DC. We'll reset from original each call.
net_orig_load=net.load.p_mw.copy()

def run_scenario(x):
    n=net.deepcopy() if False else copy.deepcopy(net)
    # reset loads to original
    n.load['p_mw']=net_orig_load.copy()
    set_scenario(n,x)
    pp.rundcpp(n, check_connectivity=False, init='dc')
    return n

n0=run_scenario(0.0)
print('slack p at x0', n0.res_ext_grid[['p_mw']].to_string())
print('line p first', n0.res_line.p_from_mw.head().to_list())
print('sum gen at x0', n0.gen.p_mw.sum()+n0.sgen.p_mw.sum())
print('sum load x0', n0.load.p_mw.sum())
# compare ext_grid as gen p
print('ext_grid_as_gen p', n0.gen.loc[n0.gen.name=='ext_grid_as_gen','p_mw'].to_list())

n1=run_scenario(100.0)
print('slack p at x100', n1.res_ext_grid[['p_mw']].to_string())
print('sum gen x100', n1.gen.p_mw.sum()+n1.sgen.p_mw.sum())
print('sum load x100', n1.load.p_mw.sum())
print('ext_grid_as_gen p', n1.gen.loc[n1.gen.name=='ext_grid_as_gen','p_mw'].to_list())

# flow sensitivity for line and trafo
f0_lines=n0.res_line.p_from_mw.values.copy()
f1_lines=n1.res_line.p_from_mw.values.copy()
print('max abs sens line', np.max(np.abs((f1_lines-f0_lines)/100)))
print('some line sensitivities')
for i in range(5): print(i, f0_lines[i], (f1_lines[i]-f0_lines[i])/100)
f0_tr=n0.res_trafo.p_hv_mw.values.copy()
f1_tr=n1.res_trafo.p_hv_mw.values.copy()
print('trafo sens', (f1_tr-f0_tr)/100)
print('trafo p0', f0_tr)
