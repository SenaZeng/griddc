import pandapower as pp, pandas as pd, numpy as np

def run_faithful(h,p):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total=h*net.load.p_mw.sum()+p
    # scale loads
    net.load['p_mw']=net.load['p_mw']*h
    if p!=0:
        pp.create_load(net,22,p_mw=p,name='dc')
    # set gen and sgen p_mw based on name; ext_grid left as slack
    for _,row in gens.iterrows():
        share=row.p_max_mw/sum_max*total
        if row.gen_id.startswith('gen_'):
            idx=int(row.gen_id.split('_')[1])
            net.gen.at[idx,'p_mw']=share
        elif row.gen_id.startswith('sgen_'):
            idx=int(row.gen_id.split('_')[1])
            net.sgen.at[idx,'p_mw']=share
        elif row.gen_id.startswith('ext_grid_'):
            # leave ext_grid, should be slack
            pass
    pp.rundcpp(net)
    return net

net=run_faithful(1,0)
print('ext_grid res', net.res_ext_grid.p_mw.values)
print('line flow first', net.res_line.p_from_mw.values[:5])
print('max diff with A_line', np.max(np.abs(net.res_line.p_from_mw.values - np.load('A_line.npy'))))
print('trafo diff', np.max(np.abs(net.res_trafo.p_hv_mw.values - np.load('A_trafo.npy'))))

net2=run_faithful(0,1)
print('ext_grid res for B', net2.res_ext_grid.p_mw.values)
print('expected ext share', 197/3405)
print('line diff B', np.max(np.abs(net2.res_line.p_from_mw.values - np.load('B_line.npy'))))
print('trafo diff B', np.max(np.abs(net2.res_trafo.p_hv_mw.values - np.load('B_trafo.npy'))))
