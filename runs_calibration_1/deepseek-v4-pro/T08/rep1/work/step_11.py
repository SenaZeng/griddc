import pandapower as pp, pandas as pd, numpy as np

def run_case(h,p):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total=h*net.load.p_mw.sum()+p
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _,row in gens.iterrows():
        pp.create_sgen(net, row.bus, p_mw=row.p_max_mw/sum_max*total, name=row.gen_id)
    net.load['p_mw']=net.load['p_mw']*h
    if p!=0: pp.create_load(net,22,p_mw=p,name='dc')
    pp.rundcpp(net)
    return net
net=run_case(1,0)
print('line abs diff max', (net.res_line.p_from_mw.abs()-net.res_line.p_to_mw.abs()).abs().max())
print('trafo abs diff max', (net.res_trafo.p_hv_mw.abs()-net.res_trafo.p_lv_mw.abs()).abs().max())
print('line p_from == -p_to max', (net.res_line.p_from_mw+net.res_line.p_to_mw).abs().max())
print('trafo p_hv == -p_lv max', (net.res_trafo.p_hv_mw+net.res_trafo.p_lv_mw).abs().max())
print('bus res p sum', net.res_bus.p_mw.sum())
print(net.res_bus[['p_mw']].head())
