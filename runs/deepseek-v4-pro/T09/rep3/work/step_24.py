import pandapower as pp, numpy as np, pandas as pd

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
limits=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
Gtot=gen_df.p_max_mw.sum()
x=np.load('flex_x.npy')
T=len(h)
P=x[0]; d=x[1:1+T]; r=x[1+T:1+2*T]
base_load=net.load.p_mw.values.copy()
base_sum=base_load.sum()
bus0_mask=net.load.bus==0
max_viol=-1; worst=None
for t in range(T):
    ht=h[t]
    xdc=P-d[t]+r[t]
    total=ht*base_sum + xdc
    net.load['p_mw']=base_load*ht
    net.load.loc[bus0_mask, 'p_mw'] += xdc
    alpha=total/Gtot
    for idx in net.gen.index:
        cap=gen_df.loc[f'gen_{idx}','p_max_mw']
        net.gen.at[idx,'p_mw']=cap*alpha
        net.gen.at[idx,'min_p_mw']=0
    for idx in net.sgen.index:
        cap=gen_df.loc[f'sgen_{idx}','p_max_mw']
        net.sgen.at[idx,'p_mw']=cap*alpha
        net.sgen.at[idx,'min_p_mw']=0
    pp.rundcpp(net, init='flat')
    flows=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
    absflows=np.abs(flows)
    margin=absflows-limits.normal_mw.values
    idx=np.argmax(margin)
    if margin[idx]>max_viol:
        max_viol=margin[idx]; worst=(t,idx,absflows[idx],limits.normal_mw.values[idx],margin[idx])
print('max_viol', max_viol, 'worst', worst)
