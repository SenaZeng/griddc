import pandapower as pp, numpy as np
net=pp.create_empty_network(sn_mva=100)
b0=pp.create_bus(net,vn_kv=110); b1=pp.create_bus(net,vn_kv=110)
pp.create_ext_grid(net,b0); pp.create_load(net,b1,p_mw=50)
pp.create_line_from_parameters(net,b0,b1,length_km=1,r_ohm_per_km=0.0,x_ohm_per_km=0.1,c_nf_per_km=0,max_i_ka=1)
pp.rundcpp(net)
print('flow',net.res_line.p_from_mw.values, 'va',net.res_bus.va_degree.values)
print('pu flow from va:', net.res_bus.va_degree.values[0]-net.res_bus.va_degree.values[1], 'deg')
# theoretical: x_pu = 0.1*100/110^2
print('x_pu',0.1*100/110**2, 'dv_pu',0.05*0.1*100/110**2)
