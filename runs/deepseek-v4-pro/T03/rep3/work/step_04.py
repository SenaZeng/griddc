import pandas as pd, pandapower as pp
net=pp.from_json('network.json')
print(net.gen[['name','bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('load selected')
print(net.load[['name','bus','p_mw','q_mvar','in_service']].to_string())
print('sum load p', net.load.p_mw.sum())
print('sum gen max', net.gen.max_p_mw.sum())
print('gen max per table csv', pd.read_csv('generators.csv').p_max_mw.sum())
