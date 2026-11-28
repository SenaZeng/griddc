import pandapower as pp, pandas as pd, numpy as np, copy, json

# Recompute F_a/F_b and optimal as before, then print margins and binding details
net_base=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
lim_df=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
h=profile['h'].to_numpy(dtype=float)
L0=net_base.load[['bus','p_mw']].groupby('bus').sum()
C_bus=gen_df.groupby('bus')['p_max_mw'].sum()
n_bus=len(net_base.bus)
L=np.zeros(n_bus); L[L0.index.to_numpy()]=L0['p_mw'].to_numpy()
C=np.zeros(n_bus); C[C_bus.index.to_numpy()]=C_bus.to_numpy()
S_L=L.sum(); S_G=C.sum()
I_a=C*(S_L/S_G)-L
I_b=C/S_G-(np.arange(n_bus)==6).astype(float)

def inj_flows(inj):
    net=copy.deepcopy(net_base)
    net.load['in_service']=False; net.gen['in_service']=False; net.sgen['in_service']=False
    for b in np.where(np.abs(inj)>1e-9)[0]:
        val=inj[b]
        if val>0: pp.create_sgen(net,b,p_mw=float(val),q_mvar=0.0,in_service=True)
        else: pp.create_load(net,b,p_mw=float(-val),q_mvar=0.0,in_service=True)
    pp.rundcpp(net, check_connectivity=False)
    return net.res_line['p_from_mw'].to_numpy(dtype=float).copy(), net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy()
la,ta=inj_flows(I_a); lb,tb=inj_flows(I_b)
Fa=np.concatenate([la,ta]); Fb=np.concatenate([lb,tb]); limits=lim_df['normal_mw'].to_numpy(dtype=float)
P = 232.4398792270531
# compute margins for each branch/hour
flows = Fa[:,None]*h[None,:] + Fb[:,None]*P
absflows=np.abs(flows)
margins=limits[:,None]-absflows
min_margin=margins.min(axis=1)
order=np.argsort(min_margin)
print('P', repr(P))
for idx in order[:10]:
    t=int(np.argmax(absflows[idx]))
    print(lim_df.branch_id.iloc[idx], 'minmargin', min_margin[idx], 'at t', t+1, 'h', h[t], 'flow', flows[idx,t], 'limit', limits[idx], 'Fa', Fa[idx], 'Fb', Fb[idx])
print('global min margin', margins.min())
# capacity margin at P for each h: S_G - (h*S_L+P), min
cap = S_G - (h*S_L+P)
print('min capacity margin', cap.min(), 'at h', h[np.argmin(cap)], 'factor max', (h.max()*S_L+P)/S_G)
# verify all generation positive max
factor=(h*S_L+P)/S_G
print('factor min max', factor.min(), factor.max())
# verify base flows at P=0 all within limits
flows0=Fa[:,None]*h[None,:]
print('P=0 max abs-limit', (np.abs(flows0)-limits[:,None]).max())
# compute upper from each branch/hour and list constraints with upper near P
print('Upper values near P:')
upper=P
for i,(a,b,Lim) in enumerate(zip(Fa,Fb,limits)):
    for ht in h:
        if abs(b)<1e-9: continue
        lo=(-Lim-a*ht)/b; hi=(Lim-a*ht)/b
        if lo>hi: lo,hi=hi,lo
        # allowed interval [lo,hi]
        # upper bound candidate hi (max P)
        if abs(hi-upper)<1e-5:
            print('branch',lim_df.branch_id.iloc[i],'h',ht,'t',np.where(h==ht)[0][0]+1,'hi',hi,'a',a,'b',b)
