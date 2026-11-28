import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load_by_bus = net.load.groupby('bus').p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
non_ext = gens[gens.gen_id!='ext_grid_0'].reset_index(drop=True)

def set_scenario(net, h, y):
    total_load = h*load_by_bus.sum() + y
    for idx in net.load.index:
        b=int(net.load.at[idx,'bus'])
        p=h*load_by_bus.get(b,0.0)
        if b==6: p+=y
        net.load.at[idx,'p_mw']=p
    for i,idx in enumerate(net.gen.index):
        net.gen.at[idx,'p_mw']=non_ext.iloc[i]['p_max_mw']*total_load/Pmax_total
    sgen_df=non_ext[non_ext.gen_id.str.startswith('sgen')].reset_index(drop=True)
    for i,idx in enumerate(net.sgen.index):
        net.sgen.at[idx,'p_mw']=sgen_df.iloc[i]['p_max_mw']*total_load/Pmax_total

def flows(h,y):
    set_scenario(net,h,y)
    pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True)
    return np.concatenate([net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values])
F10=flows(1.0,0.0)
F01=flows(0.0,1.0)
Ftest=flows(0.53,137.0)
pred=0.53*F10+137.0*F01
print('max diff', np.max(np.abs(Ftest-pred)))
print('max abs flow test', np.max(np.abs(Ftest)))
# Test for flexible solution y vector: use coefficients to compute all flows max abs vs limits and min margin
sol=np.load('/work/solution_flex_orig.npz')
y=sol['y']; P=float(sol['P'])
print('P',P)
d=np.load('/work/coeff_orig.npz'); A=d['A']; B=d['B']; L=pd.read_csv('limits.csv')['normal_mw'].values
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
flow=A[None,:]*h[:,None] + B[None,:]*y[:,None]
print('flow shape', flow.shape)
absflow=np.abs(flow)
margin=(L[None,:]-absflow)
print('min margin MW', margin.min(), 'at hour/branch', np.unravel_index(np.argmin(margin), margin.shape))
viol=np.where(margin < -1e-7)
print('viol count', len(viol[0]))
print('binding constraints count (<1e-5)', np.sum(margin<1e-5))
print('max abs flow', absflow.max())
# Which branch at min margin
hh,bb=np.unravel_index(np.argmin(margin), margin.shape)
print('hour',hh+1,'h',h[hh],'branch',bb, 'flow', flow[hh,bb], 'limit',L[bb])
# Verify y interval consistency for original
Ymin=np.maximum(0, np.max([], axis=0) if False else 0)
print('done')