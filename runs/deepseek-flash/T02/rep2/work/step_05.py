import pandapower as pp
net = pp.from_json('network.json')
print(net.trafo[['from_bus','to_bus','sn_mva','vk_percent','vkr_percent','pfe_kw','i0_percent','in_service','parallel']])
print(net.load[['bus','p_mw','q_mvar','in_service']])
print(net.gen[['bus','p_mw','max_p_mw','in_service']])
print(net.sgen[['bus','p_mw','max_p_mw','in_service']])
print(net.shunt)
print(net.ext_grid[['bus','p_mw','in_service']])
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','max_i_ka','in_service','parallel']])
