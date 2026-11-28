import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
limits=pd.read_csv('limits.csv')
print('lines compare:')
print(net.line[['from_bus','to_bus']].to_string())
print(limits[limits.branch_id.str.startswith('line')][['branch_id','from_bus','to_bus']].to_string())
print('trafos compare:')
print(net.trafo[['hv_bus','lv_bus']].to_string())
print(limits[limits.branch_id.str.startswith('trafo')][['branch_id','from_bus','to_bus']].to_string())
