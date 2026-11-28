import pandapower as pp
net=pp.from_json('network.json')
print(net.bus[['name','vn_kv']])
print(net.trafo[['hv_bus','lv_bus','vn_hv_kv','vn_lv_kv','shift_degree','tap_pos','tap_neutral','tap_min','tap_max','tap_side','tap_step_percent']])
