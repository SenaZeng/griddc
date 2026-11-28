import pandapower as pp
import pandas as pd
import numpy as np

net0 = pp.from_json('network.json')
D = float(net0.load.p_mw.sum())
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
C = float(gen_df.p_max_mw.sum())
base_load = net0.load.set_index('bus')['p_mw'].reindex(net0.bus.index, fill_value=0.0)

def set_gens(n, P):
    alpha = (D+P)/C
    for _, row in gen_df.iterrows():
        gid=row.gen_id; p=row.p_max_mw*alpha
        if gid.startswith('gen_'):
            n.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'):
            n.sgen.at[int(gid[5:]),'p_mw']=p
        elif gid.startswith('ext_grid_'):
            n.ext_grid.at[int(gid[9:]),'max_p_mw']=row.p_max_mw
            n.ext_grid.at[int(gid[9:]),'min_p_mw']=0.0

def make_net(P, outage=None):
    n=pp.from_json('network.json')
    for b in n.load.bus.unique():
        n.load.loc[n.load.bus==b,'p_mw']=base_load[b]
    n.load.loc[n.load.bus==1,'p_mw']+=P
    set_gens(n,P)
    if outage:
        if outage.startswith('line_'):
            n.line.at[int(outage[5:]),'in_service']=False
        elif outage.startswith('trafo_'):
            n.trafo.at[int(outage[6:]),'in_service']=False
    pp.rundcpp(n, init='flat')
    return n

def all_flows(n):
    return n.res_line['p_from_mw'].values, n.res_trafo['p_hv_mw'].values

def limits_arrays():
    line_n=np.full(len(net0.line),np.nan); line_e=np.full(len(net0.line),np.nan)
    trafo_n=np.full(len(net0.trafo),np.nan); trafo_e=np.full(len(net0.trafo),np.nan)
    for _,row in limits_df.iterrows():
        bid=row.branch_id; idx=int(bid.split('_',1)[1])
        if bid.startswith('line_'):
            line_n[idx]=row.normal_mw; line_e[idx]=row.emergency_mw
        else:
            trafo_n[idx]=row.normal_mw; trafo_e[idx]=row.emergency_mw
    return line_n,line_e,trafo_n,trafo_e

P=144.8980701100621
line_n,line_e,trafo_n,trafo_e=limits_arrays()
# normal actual margins
n=make_net(P,None)
lf,tf=all_flows(n)
print('Normal at P optimal')
for i in range(len(lf)):
    print('line',i,'flow',lf[i],'lim',line_n[i],'margin',line_n[i]-abs(lf[i]))
for i in range(len(tf)):
    print('trafo',i,'flow',tf[i],'lim',trafo_n[i],'margin',trafo_n[i]-abs(tf[i]))

print('\nOutage line_8 at P optimal')
n8=make_net(P,'line_8')
lf8,tf8=all_flows(n8)
print('outaged line_8 flow', lf8[8] if not np.isnan(lf8[8]) else 'nan')
for i in range(len(lf8)):
    if i==8: continue
    lim=line_e[i]
    mar=lim-abs(lf8[i])
    if mar < 5 or abs(lf8[i])>lim:
        print('line',i,'flow',lf8[i],'emer lim',lim,'margin',mar)
for i in range(len(tf8)):
    lim=trafo_e[i]
    mar=lim-abs(tf8[i])
    if mar < 5 or abs(tf8[i])>lim:
        print('trafo',i,'flow',tf8[i],'emer lim',lim,'margin',mar)

# Check all outages actual at P for min margins
print('\nAll outages min margins at P')
for bid in limits_df.branch_id:
    # skip line_9 disconnected
    if bid=='line_9': continue
    n=make_net(P,bid)
    lf,tf=all_flows(n)
    line_l=line_e.copy(); trafo_l=trafo_e.copy()
    if bid.startswith('line_'):
        line_l[int(bid[5:])]=np.nan
    else:
        trafo_l[int(bid[6:])]=np.nan
    margins=[]
    for i in range(len(lf)):
        if not np.isnan(line_l[i]):
            margins.append(line_l[i]-abs(lf[i]))
    for i in range(len(tf)):
        if not np.isnan(trafo_l[i]):
            margins.append(trafo_l[i]-abs(tf[i]))
    if margins:
        minmar=min(margins)
    else:
        minmar=np.inf
    if minmar < 0.001:
        idx_marg = np.argmin(margins)
        print('violation/min', bid, minmar, 'idx', idx_marg)
    if minmar < 0.5:
        print('tight', bid, minmar)
