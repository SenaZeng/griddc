import pandapower as pp
net=pp.from_json('network.json')
pd=__import__('pandas')
with open('net_tables.txt','w') as f:
    f.write('LINE\n'+net.line.to_string()+'\n')
    f.write('TRAFO\n'+net.trafo.to_string()+'\n')
    f.write('BUS\n'+net.bus.to_string()+'\n')
    f.write('LOAD\n'+net.load.to_string()+'\n')
print('written')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','max_i_ka','in_service']].to_string())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','shift_degree','tap_pos','tap_neutral','in_service']].to_string())
