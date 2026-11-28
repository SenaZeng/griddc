import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r']); P=158.4; T=168
q=P-d+r
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
hs=pd.read_csv('load_profile.csv')['h'].values
base_total=float(net.load.p_mw.sum()); total_max=float(gens.p_max_mw.sum())
base_loads=net.load.p_mw.copy()
def set_case(net,h,qv):
    S=h*base_total+qv; alpha=S/total_max
    net.gen.p_mw=net.gen.max_p_mw*alpha; net.sgen.p_mw=net.sgen.max_p_mw*alpha
    net.load.p_mw=base_loads*h
    mask=net.load.bus==6
    if mask.any(): net.load.loc[mask,'p_mw']+=qv/mask.sum()
for t in [45,46,47]:
    h=hs[t]; qv=q[t]; set_case(net,h,qv); net.line.in_service=True; net.trafo.in_service=True
    pp.rundcpp(net, calculate_voltage_angles=True)
    f_default=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
    pp.rundcpp(net, init='flat', calculate_voltage_angles=True)
    f_flat=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
    print(t+1, 'diff max', np.abs(f_default-f_flat).max())
