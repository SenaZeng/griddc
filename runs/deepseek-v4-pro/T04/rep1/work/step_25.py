import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx

# load candidate
with open('dispatch_candidate.json') as f:
    dispatch = json.load(f)
print('dispatch loaded', dispatch)

gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
normal = dict(zip(limits_df['branch_id'], limits_df['normal_mw']))
emerg = dict(zip(limits_df['branch_id'], limits_df['emergency_mw']))

# Build mapping from gen_id to type/table index
# net.gen and net.sgen names? Check names are gen_0 etc? Earlier printed sgen names None but index names? Let's inspect.
net0 = pp.from_json('network.json')
print('net.gen name', net0.gen.name.tolist())
print('net.sgen name', net0.sgen.name.tolist())
