import pandapower as pp, pandas as pd, numpy as np

def run_flows(Pdc):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    Pbg=net.load.p_mw.sum(); S=gens.p_max_mw.sum(); alpha=(Pbg+Pdc)/S
    for idx,row in gens.iterrows():
        gid=row.gen_id; pmax=row.p_max_mw; p=pmax*alpha
        if gid.startswith('gen_'):
            i=int(gid.rsplit('_',1)[1]); net.gen.at[i,'p_mw']=p
        elif gid.startswith('sgen_'):
            i=int(gid.rsplit('_',1)[1]); net.sgen.at[i,'p_mw']=p
    if Pdc: pp.create_load(net,bus=8,p_mw=Pdc,q_mvar=0,name='dc')
    pp.rundcpp(net,check_connectivity=False,init='flat')
    return net.res_line['p_from_mw'].values.copy(), net.res_trafo['p_hv_mw'].values.copy()

limits=pd.read_csv('limits.csv')
for P in [246.22997500016953, 246.329975]:
    l,t=run_flows(P)
    viol=[]
    for _,row in limits.iterrows():
        bid=row.branch_id; L=row.normal_mw
        if bid.startswith('line_'):
            f=l[int(bid.rsplit('_',1)[1])]
        else:
            f=t[int(bid.rsplit('_',1)[1])]
        if abs(f)>L+1e-6:
            viol.append((bid,f,L,abs(f)-L))
    print('P',P,'violations',viol[:5])
    # line 9 flow
    print('line_9', l[9], 'limit', limits.loc[limits.branch_id=='line_9','normal_mw'].iloc[0])
