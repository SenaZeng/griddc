import pandapower as pp, numpy as np, pandas as pd

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
limits=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
Gtot=gen_df.p_max_mw.sum()
x=np.load('flex_x.npy')
T=len(h)
P=x[0]; d=x[1:1+T]; r=x[1+T:1+2*T]
print('P',P)
# function set case
load_by_bus=net.load.groupby('bus').p_mw.sum()
cap_by_bus=gen_df.groupby('bus').p_max_mw.sum()
max_viol=0
max_lines=[]; 
# For speed maybe all hours but ok 168*rundcpp maybe ~ seconds. Let's run.
for t in range(T):
    ht=h[t]
    xdc=P-d[t]+r[t]
    total=ht*net.load.p_mw.sum() + xdc  # but net.load.p_mw may change later; store original
    # actually use original load p_mw from network file
    # We need reset net.load each time
    if t==0:
        base_load=net.load.p_mw.values.copy()
    net.load['p_mw']=base_load*ht
    # add datacenter load at bus0; we could modify existing load at bus0 or add? net.load row0 is bus0 background; easiest add to bus0 row? We'll set extra as separate? Use net.load row for bus0 add xdc if exists; bus0 has load row 0.
    # bus0 has one load row. add xdc to it.
    net.load.loc[net.load.bus==0, 'p_mw'] += xdc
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
    viol=np.max(np.abs(flows)-limits.normal_mw.values)
    if viol>max_viol:
        max_viol=viol
        max_lines=[(t, np.argmax(np.abs(flows)-limits.normal_mw.values), np.abs(flows).max(), limits.normal_mw.values[np.argmax(np.abs(flows)-limits.normal_mw.values)])]
    elif viol==max_viol:
        pass
print('max_viol', max_viol, 'max_lines', max_lines[:5])
# also ext grid power range
