import pandapower as pp
import pandas as pd, numpy as np
gen_df=pd.read_csv('generators.csv')
net=pp.from_json('network.json')
D=float(net.load.p_mw.sum()); C=float(gen_df.p_max_mw.sum())
base_load=net.load.set_index('bus')['p_mw'].reindex(net.bus.index, fill_value=0.0)
P=144.8980701100621
def make(outage=None):
    n=pp.from_json('network.json')
    for b in n.load.bus.unique(): n.load.loc[n.load.bus==b,'p_mw']=base_load[b]
    n.load.loc[n.load.bus==1,'p_mw']+=P
    alpha=(D+P)/C
    for _,row in gen_df.iterrows():
        gid=row.gen_id; p=row.p_max_mw*alpha
        if gid.startswith('gen_'): n.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): n.sgen.at[int(gid[5:]),'p_mw']=p
        elif gid.startswith('ext_grid_'): n.ext_grid.at[int(gid[9:]),'max_p_mw']=row.p_max_mw; n.ext_grid.at[int(gid[9:]),'min_p_mw']=0.0
    if outage:
        n.line.at[int(outage[5:]),'in_service']=False
    pp.rundcpp(n, init='flat')
    return n
for o in [None,'line_8']:
    n=make(o)
    print('outage',o,'ext_grid p', n.res_ext_grid.p_mw[0], 'gen+sgen sum', n.gen.p_mw.sum()+n.sgen.p_mw.sum(), 'load sum', n.load.p_mw.sum())
