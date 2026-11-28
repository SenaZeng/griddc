import pandapower as pp, pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
co=np.load('coeffs.npz')
branch_types=co['branch_types']; branch_indices=co['branch_indices']; Lnorm=co['Lnorm']; Lemer=co['Lemer']
cont_types=co['cont_types']; cont_indices=co['cont_indices']
Psum=3405.0
gen_df=pd.read_csv('generators.csv'); base_net=pp.from_json('network.json'); bg_total=base_net.load.p_mw.sum()
def build_net(h,x,out=None):
    net=pp.from_json('network.json')
    net.load['p_mw']=net.load['p_mw']*h
    net.load['q_mvar']=net.load['q_mvar']*h
    if x!=0: pp.create_load(net, bus=7, p_mw=x, q_mvar=0.0)
    total=bg_total*h+x
    for _,row in gen_df.iterrows():
        p=row.p_max_mw*total/Psum
        if row.gen_id.startswith('gen_'):
            net.gen.at[int(row.gen_id.split('_')[1]),'p_mw']=p
        elif row.gen_id.startswith('sgen_'):
            net.sgen.at[int(row.gen_id.split('_')[1]),'p_mw']=p
    if out:
        typ,idx=out
        if typ=='line': net.line.at[idx,'in_service']=False
        else: net.trafo.at[idx,'in_service']=False
    return net
def run(h,x,out=None):
    net=build_net(h,x,out)
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return np.concatenate([net.res_line.p_from_mw.values.astype(float), net.res_trafo.p_hv_mw.values.astype(float)])
with open('intervals.json') as f: data=json.load(f)
intervals=data['intervals']; hours=data['hours']
for h_val in [1.0,0.99,0.96]:
    t=hours.index(h_val)
    ub=intervals[t][1]
    x=ub
    print('checking h',h_val,'x',x)
    F=run(h_val,x)
    print('base max viol', np.max(np.abs(F)-Lnorm))
    worst=None
    for ci in range(len(cont_types)):
        typ=cont_types[ci]; idx=cont_indices[ci]
        F=run(h_val,x,(typ,idx))
        mask=~((branch_types==typ)&(branch_indices==idx))
        v=np.max(np.abs(F[mask])-Lemer[mask])
        if worst is None or v>worst[0]: worst=(v,typ,idx)
    print('cont worst viol', worst)
