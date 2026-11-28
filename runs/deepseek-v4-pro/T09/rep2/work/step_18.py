import pandapower as pp
net=pp.from_json('network.json')
print(net.sn_mva)
print(net.bus.vn_kv)
print(net.trafo[['vn_hv_kv','vn_lv_kv']])
