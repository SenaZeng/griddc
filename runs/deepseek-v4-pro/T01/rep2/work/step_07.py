import pandapower as pp
net = pp.from_json('network.json')
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
print(net.res_trafo.columns.tolist())
print(net.res_trafo.head().to_string())
print(net.res_line.columns.tolist())
