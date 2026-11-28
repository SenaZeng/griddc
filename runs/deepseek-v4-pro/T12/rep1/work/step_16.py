import pandapower as pp
net0=pp.from_json('network.json')
print(net0.trafo[['tap_pos','tap_neutral','tap_side','shift_degree','vk_percent','vkr_percent']])
print(net0.line[['r_ohm_per_km','x_ohm_per_km']].head())
