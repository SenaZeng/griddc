import pandas as pd, pandapower as pp
net = pp.from_json('network.json')
print('gen:\n', net.gen[['bus','p_mw','slack','in_service']].to_string())
print('load:\n', net.load[['bus','p_mw','scaling','in_service']].to_string())
print('total base load', net.load.p_mw.sum())
print('sgen sum', net.sgen.p_mw.sum())
print(net.bus.index.tolist())