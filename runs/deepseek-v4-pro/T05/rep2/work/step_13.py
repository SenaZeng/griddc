import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
print(net.load[['bus','p_mw','in_service']].to_string())
print('in_service loads sum', net.load.loc[net.load.in_service,'p_mw'].sum(), 'all sum', net.load.p_mw.sum())
print('lines in_service all?', net.line.in_service.all())
print('trafos in_service all?', net.trafo.in_service.all())
