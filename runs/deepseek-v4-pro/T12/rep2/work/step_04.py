import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
pd.set_option('display.max_columns', None); pd.set_option('display.width', 200)
print(net.gen[['name','bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print(net.sgen[['name','bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print(net.ext_grid[['name','bus','vm_pu','min_p_mw','max_p_mw','in_service']].to_string())
print(net.load[['name','bus','p_mw','in_service']].to_string())
print('total load', net.load.p_mw.sum())
print('gen max sum from csv', pd.read_csv('generators.csv').p_max_mw.sum())