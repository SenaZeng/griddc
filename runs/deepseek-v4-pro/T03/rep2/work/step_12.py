import pandapower as pp
import pandas as pd, numpy as np
# quick compute line0 in outage line8 at P=0,1
net=pp.from_json('network.json')
D=float(net.load.p_mw.sum())
gen_df=pd.read_csv('generators.csv'); C=float(gen_df.p_max_mw.sum())
base_load=net.load.set_index('bus')['p_mw'].reindex(net.bus.index, fill_value=0.0)
def make(P):
    n=pp.from_json('network.json')
    for b in n.load.bus.unique(): n.load.loc[n.load.bus==b,'p_mw']=base_load[b]
    n.load.loc[n.load.bus==1,'p_mw']+=P
    alpha=(D+P)/C
    for _,row in gen_df.iterrows():
        gid=row.gen_id; p=row.p_max_mw*alpha
        if gid.startswith('gen_'): n.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): n.sgen.at[int(gid[5:]),'p_mw']=p
        elif gid.startswith('ext_grid_'): n.ext_grid.at[int(gid[9:]),'max_p_mw']=row.p_max_mw; n.ext_grid.at[int(gid[9:]),'min_p_mw']=0.0
    n.line.at[8,'in_service']=False
    pp.rundcpp(n, init='flat')
    return n.res_line.at[0,'p_from_mw']
f0=make(0); f1=make(1)
print('f0,f1,s',f0,f1,f1-f0)
L=168.529
P=(L-f0)/(f1-f0)
print('P from positive flow',P)
print('flow at P', f0+(f1-f0)*P)
