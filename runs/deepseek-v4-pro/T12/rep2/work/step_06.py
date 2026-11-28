import pandapower as pp
import pandas as pd, numpy as np
net=pp.from_json('network.json')
Psum=3405.0
bg_total=net.load.p_mw.sum()
print('bg_total', bg_total)
gen_df=pd.read_csv('generators.csv')
# gen/sgen p max mapping from net
# We'll create function run_scenario(h,x, out=None)
def run_scenario(h, x, out_branch=None):
    net2=pp.from_json('network.json')
    # scale loads
    net2.load['p_mw'] = net2.load['p_mw'] * h
    net2.load['q_mvar'] = net2.load['q_mvar'] * h  # not needed
    if x != 0:
        pp.create_load(net2, bus=7, p_mw=x, q_mvar=0.0)
    total_load = bg_total*h + x
    # set non-slack generators
    # net2.gen indexes correspond to gen_0..9
    for idx,row in gen_df.iterrows():
        bid=row.bus
        pmax=row.p_max_mw
        p=pmax*total_load/Psum
        if row.gen_id.startswith('gen_'):
            # gen index after gen_
            gidx=int(row.gen_id.split('_')[1])
            net2.gen.at[gidx,'p_mw']=p
            net2.gen.at[gidx,'min_p_mw']=0
            net2.gen.at[gidx,'max_p_mw']=pmax
            net2.gen.at[gidx,'in_service']=True
        elif row.gen_id.startswith('sgen_'):
            gidx=int(row.gen_id.split('_')[1])
            net2.sgen.at[gidx,'p_mw']=p
            net2.sgen.at[gidx,'min_p_mw']=0
            net2.sgen.at[gidx,'max_p_mw']=pmax
            net2.sgen.at[gidx,'in_service']=True
        elif row.gen_id.startswith('ext_grid_'):
            # ext_grid index 0
            pass
    # net2.ext_grid at bus12 as slack, no p setting
    if out_branch is not None:
        typ,idx=out_branch
        if typ=='line':
            net2.line.at[idx,'in_service']=False
        else:
            net2.trafo.at[idx,'in_service']=False
    try:
        pp.rundcpp(net2, check_connectivity=False, init='flat')
    except Exception as e:
        return None, str(e)
    return net2, None

net2,err=run_scenario(1.0,0.0)
print('err', err)
if net2:
    print('res ext', net2.res_ext_grid)
    print('res gen sum', net2.res_gen.p_mw.sum(), 'res sgen sum', net2.res_sgen.p_mw.sum(), 'load sum', net2.res_load.p_mw.sum())
    print('line flows first')
    print(net2.res_line[['p_from_mw','p_to_mw','loading_percent']].head())
    print('trafo flows')
    print(net2.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
    print('branch flow line_0', net2.res_line.p_from_mw[0], net2.res_line.p_to_mw[0])
    print('trafo0', net2.res_trafo.p_hv_mw[0], net2.res_trafo.p_lv_mw[0])