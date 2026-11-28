import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net0=pp.from_json('network.json'); P_bg=net0.load['p_mw'].sum(); P_sum=3405.0
def build(Pdc):
    net=pp.from_json('network.json'); f=(P_bg+Pdc)/P_sum
    net.gen['p_mw']=net.gen['max_p_mw']*f
    net.sgen['p_mw']=net.sgen['max_p_mw']*f
    pp.create_sgen(net,12,p_mw=197*f,max_p_mw=197)
    pp.create_load(net,13,p_mw=Pdc)
    return net
for delta in [1,10,100,1000]:
    n0=build(0); pp.rundcpp(n0, calculate_voltage_angles=True); a=n0.res_line.at[9,'p_from_mw']
    nd=build(delta); pp.rundcpp(nd, calculate_voltage_angles=True); b=(nd.res_line.at[9,'p_from_mw']-a)/delta
    P=(146.99-a)/b
    print(delta, a, b, P)
