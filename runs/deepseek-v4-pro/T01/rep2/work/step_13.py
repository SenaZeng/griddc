import pandapower as pp, pandas as pd, numpy as np
gen_csv = pd.read_csv('generators.csv')
Pmax_sum = gen_csv['p_max_mw'].sum()
Pdc = 246.22997499961352

def set_units(net, total_load):
    for _,row in gen_csv.iterrows():
        gid=row['gen_id']; pmax=float(row['p_max_mw']); p=pmax*total_load/Pmax_sum
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('ext_grid_'):
            pass

def build_orig(Pdc):
    net = pp.from_json('network.json')
    net.load.loc[net.load['bus']==8, 'p_mw'] += Pdc
    total_load = net.load['p_mw'].sum()
    set_units(net, total_load)
    return net

def build_alt(Pdc):
    net = pp.from_json('network.json')
    net.load.loc[net.load['bus']==8, 'p_mw'] += Pdc
    total_load = net.load['p_mw'].sum()
    for _,row in gen_csv.iterrows():
        gid=row['gen_id']; pmax=float(row['p_max_mw']); p=pmax*total_load/Pmax_sum
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('ext_grid_'):
            idx=int(gid.split('_')[-1])
            net.ext_grid.at[idx,'in_service']=False
            pp.create_sgen(net, bus=int(row['bus']), p_mw=p, q_mvar=0, name='ext_as_sgen')
    pp.create_ext_grid(net, bus=0, vm_pu=1.0, min_p_mw=-9999, max_p_mw=9999, name='dummy_slack')
    return net

n1=build_orig(Pdc); pp.rundcpp(n1)
n2=build_alt(Pdc); pp.rundcpp(n2)
print('orig line_9', n1.res_line.loc[9,'p_from_mw'])
print('alt  line_9', n2.res_line.loc[9,'p_from_mw'])
print('orig trafo_1', n1.res_trafo.loc[1,'p_hv_mw'])
print('alt  trafo_1', n2.res_trafo.loc[1,'p_hv_mw'])
print('max line diff', np.max(np.abs(n1.res_line['p_from_mw'].values - n2.res_line['p_from_mw'].values)))
print('max trafo diff', np.max(np.abs(n1.res_trafo['p_hv_mw'].values - n2.res_trafo['p_hv_mw'].values)))
print('orig ext p', n1.res_ext_grid['p_mw'].values, 'alt slack p', n2.res_ext_grid['p_mw'].values)
