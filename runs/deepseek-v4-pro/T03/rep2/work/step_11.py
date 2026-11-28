import pandapower as pp
import pandas as pd, numpy as np
gen_df=pd.read_csv('generators.csv')
net=pp.from_json('network.json')
D=float(net.load.p_mw.sum()); C=float(gen_df.p_max_mw.sum())
P=144.8980701100621
alpha=(D+P)/C
print('alpha',alpha,'total gen',C*alpha,'total load+P',D+P,'ext',197*alpha,'gen3',0*alpha)
print('capacity slack',C-D)
# Verify all gen outputs within max
for _,row in gen_df.iterrows():
    print(row.gen_id, row.p_max_mw*alpha, '<=', row.p_max_mw)
