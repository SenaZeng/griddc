import pandapower as pp, numpy as np, copy, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
# add sgen at slack bus 12
pp.create_sgen(net, bus=12, p_mw=0.0, name='test_sgen_slack')
n1=copy.deepcopy(net); n1.sgen.loc[n1.sgen.name=='test_sgen_slack','p_mw']=100.0
n2=copy.deepcopy(net); n2.sgen.loc[n2.sgen.name=='test_sgen_slack','p_mw']=0.0
pp.rundcpp(n1, check_connectivity=False); pp.rundcpp(n2, check_connectivity=False)
f1=n1.res_line.p_from_mw.values.copy(); f2=n2.res_line.p_from_mw.values.copy()
print('max diff sgen at slack bus', np.max(np.abs(f1-f2)))
print('res slack p', n1.res_ext_grid.p_mw.values, n2.res_ext_grid.p_mw.values)
# vary sgen at non-slack bus 0
n3=copy.deepcopy(net); n3.sgen.at[0,'p_mw']=100.0
n4=copy.deepcopy(net); n4.sgen.at[0,'p_mw']=0.0
pp.rundcpp(n3, check_connectivity=False); pp.rundcpp(n4, check_connectivity=False)
f3=n3.res_line.p_from_mw.values.copy(); f4=n4.res_line.p_from_mw.values.copy()
print('max diff sgen at bus0', np.max(np.abs(f3-f4)))
print('slack p bus0 test', n3.res_ext_grid.p_mw.values, n4.res_ext_grid.p_mw.values)