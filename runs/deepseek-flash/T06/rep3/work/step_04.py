import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
print(net.gen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print(net.sgen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print(net.load[['bus','p_mw','in_service']].to_string())
print('load sum', net.load.p_mw.sum())
print('gens sum', net.gen.max_p_mw.sum())
print('sgens sum', net.sgen.max_p_mw.sum())
print(open('generators.csv').read())
