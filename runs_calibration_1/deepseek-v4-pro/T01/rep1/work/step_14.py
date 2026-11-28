import pandapower as pp
net=pp.from_json('network.json')
print(net.gen.columns.tolist())
print(net.gen[['bus','p_mw','min_p_mw','max_p_mw','controllable']])
print(net.sgen.columns.tolist())
print(net.sgen[['bus','p_mw','min_p_mw','max_p_mw','controllable']])
print(net.trafo[['hv_bus','lv_bus','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_pos','tap_neutral','tap_min','tap_max','tap_side','tap_step_percent','tap_changer_type']])
