import pandas as pd, pandapower as pp
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
net=pp.from_json('network.json')
print(net.load[['bus','p_mw','scaling','in_service']])
print(net.sgen[['bus','p_mw','in_service']])
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service']])
print(net.ext_grid[['bus','p_mw','in_service']])
print(net.bus[['name','vn_kv','in_service']])
print(net.shunt)
