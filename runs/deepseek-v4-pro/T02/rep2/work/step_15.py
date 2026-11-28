import pandas as pd, json, numpy as np

gen=pd.read_csv('generators.csv')
# Dispatch from LP, rounded (verified feasible)
x = {
 'gen_0':20.0,
 'gen_1':20.0,
 'gen_2':83.7185,
 'gen_3':0.0,
 'gen_4':12.0,
 'gen_5':155.0,
 'gen_6':400.0,
 'gen_7':400.0,
 'gen_8':50.0,
 'gen_9':155.0,
 'sgen_0':20.0,
 'sgen_1':76.0,
 'sgen_2':76.0,
 'sgen_3':20.0,
 'sgen_4':76.0,
 'sgen_5':76.0,
 'sgen_6':100.0,
 'sgen_7':100.0,
 'sgen_8':197.0,
 'sgen_9':197.0,
 'sgen_10':12.0,
 'sgen_11':12.0,
 'sgen_12':12.0,
 'sgen_13':12.0,
 'sgen_14':155.0,
 'sgen_15':50.0,
 'sgen_16':50.0,
 'sgen_17':50.0,
 'sgen_18':50.0,
 'sgen_19':50.0,
 'sgen_20':155.0,
 'sgen_21':350.0,
 'ext_grid_0':197.0,
}
# Check all gen ids and bounds
ok=True
for gid in gen['gen_id']:
    if gid not in x: print('missing', gid); ok=False
    else:
        row=gen[gen['gen_id']==gid].iloc[0]
        if x[gid] < -1e-9 or x[gid] > row['p_max_mw']+1e-9:
            print('bound issue', gid, x[gid], row['p_max_mw']); ok=False
print('all present/bounded', ok)
print('sum dispatch', sum(x.values()))
net = __import__('pandapower').from_json('network.json')
load_sum = net.load.p_mw.sum()
print('load_sum', load_sum)
value = 414.7435
print('balance diff', sum(x.values()) - (load_sum+value))
ans={'value': value, 'dispatch': x}
with open('answer.json','w') as f: json.dump(ans, f, indent=2)
print(open('answer.json').read())
