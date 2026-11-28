import pandapower as pp, pandas as pd, numpy as np, warnings, pickle
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
Ptot=gens.p_max_mw.sum(); Bg=net.load.p_mw.sum()
gen_pmax=net.gen.max_p_mw.values.astype(float); sgen_pmax=net.sgen.max_p_mw.values.astype(float)
net.gen['min_p_mw']=0; net.sgen['min_p_mw']=0; net.ext_grid['min_p_mw']=-1e9; net.ext_grid['max_p_mw']=1e9

def set_case(h,x):
    total_load=h*Bg+x; s=total_load/Ptot
    net.gen.p_mw=gen_pmax*s; net.sgen.p_mw=sgen_pmax*s
    for idx in net.load.index:
        bus=int(net.load.at[idx,'bus']); base=net.load.at[idx,'p_mw']; val=h*base
        if bus==7: val+=x
        net.load.at[idx,'p_mw']=val

def run_flows():
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
    lf={i: net.res_line.at[i,'p_from_mw'] for i in range(len(net.line))}
    tf={i: net.res_trafo.at[i,'p_hv_mw'] for i in range(len(net.trafo))}
    return lf,tf

net.line.at[0,'in_service']=False
set_case(1,0); lf_bg, tf_bg=run_flows()
print('line_12 bg after line0 out', lf_bg[12])
print('line_0 line_12 from res?', net.res_line.at[12,'p_from_mw'])
print('line_0 status?', net.line.at[0,'in_service'])
# also compute normal for compare
net.line.at[0,'in_service']=True
set_case(1,0); lf_n, tf_n=run_flows()
print('normal line_12', lf_n[12])
# now line0 out again and compute dc
net.line.at[0,'in_service']=False
set_case(0,1); lf_dc, tf_dc=run_flows()
print('line_12 dc after line0 out', lf_dc[12])
print('res line 12', net.res_line.at[12,'p_from_mw'])
