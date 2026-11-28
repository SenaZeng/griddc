import pandas as pd, numpy as np, pandapower as pp
net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
print('gen max sum', gen_df.p_max_mw.sum())
print('load sum', net.load.p_mw.sum())
print('gen bus max sum:')
print(gen_df.groupby('bus').p_max_mw.sum().sort_index())
print('load by bus:')
print(net.load.groupby('bus').p_mw.sum().sort_index())
print('net sgen/gen/ext_grid original total', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.ext_grid.p_mw.sum())
# modify line17 limits in limits df
limits.loc[limits.branch_id=='line_17','normal_mw']=460.121
limits.loc[limits.branch_id=='line_17','emergency_mw']=552.145
print(limits[limits.branch_id=='line_17'])