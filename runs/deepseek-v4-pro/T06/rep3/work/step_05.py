import pandapower as pp
import numpy as np
net=pp.from_json('network.json')
# set all loads fixed? We'll just run normal power flow twice changing ext_grid p_mw
net.ext_grid['p_mw']=100.0
pp.rundcpp(net, check_connectivity=False)
f1=net.res_line['p_from_mw'].values.copy()
print('ext_grid res 1', net.res_ext_grid[['p_mw']].to_string())
net.ext_grid['p_mw']=0.0
pp.rundcpp(net, check_connectivity=False)
f2=net.res_line['p_from_mw'].values.copy()
print('ext_grid res 2', net.res_ext_grid[['p_mw']].to_string())
print('max diff line flows', np.max(np.abs(f1-f2)))
print('f1 first', f1[:5])
print('f2 first', f2[:5])