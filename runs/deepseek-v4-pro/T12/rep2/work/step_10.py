import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, warnings, time
warnings.filterwarnings('ignore')
# load coeffs
co=np.load('coeffs.npz')
branch_ids=co['branch_ids']; branch_types=co['branch_types']; branch_indices=co['branch_indices']
Lnorm=co['Lnorm']; Lemer=co['Lemer']; F_h1=co['F_h1']; F_x1=co['F_x1']
cont_types=co['cont_types']; cont_indices=co['cont_indices']; cont_Fh=co['cont_Fh']; cont_Fx=co['cont_Fx']

# Recreate optimal schedule from LP quickly (or load saved?)
# For now run a small LP? We can just test interval method at h=1,x=ub.
# But build nets function.
Psum=3405.0; P=157.3
base_net=pp.from_json('network.json'); bg_total=base_net.load.p_mw.sum()
gen_df=pd.read_csv('generators.csv')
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
def flows(net):
    return np.concatenate([net.res_line.p_from_mw.values.astype(float), net.res_trafo.p_hv_mw.values.astype(float)])
def run(h,x,out=None):
    net=build_net(h,x,out)
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return flows(net)

# Verify linearity for a few contingencies
for typ,idx in [('line',0),('trafo',0),('line',20),('trafo',4),('line',10)]:
    net=build_net(0.7,123.4,(typ,idx))
    pp.rundcpp(net, check_connectivity=False, init='flat')
    Fd=flows(net)
    # get coeff for this cont
    ci=np.where((cont_types==typ)&(cont_indices==idx))[0]
    if len(ci)==0:
        print(typ,idx,'not in cont list')
        continue
    ci=ci[0]
    Fh=cont_Fh[ci]; Fx=cont_Fx[ci]
    pred=0.7*Fh+123.4*Fx
    print(typ,idx,'max diff',np.max(np.abs(Fd-pred)))

# direct check at hour with h=1 and x=ub=151.032022222
h=1.0
with open('intervals.json') as f: data=json.load(f)
intervals=data['intervals']; hours=data['hours']
t=hours.tolist().index(1.0)
ub=intervals[t][1]
x=ub
print('checking h=1 x=',x)
F=run(h,x)
viol_base=np.max(np.abs(F)-Lnorm)
print('base max viol', viol_base)
worst=None
for ci in range(len(cont_types)):
    typ=cont_types[ci]; idx=cont_indices[ci]
    F=run(h,x,(typ,idx))
    # skip branch itself
    mask=~((branch_types==typ)&(branch_indices==idx))
    v=np.max(np.abs(F[mask])-Lemer[mask])
    if worst is None or v>worst[0]: worst=(v,typ,idx)
print('cont worst viol', worst)
# also check hour 41 h=0.99 ub? maybe any with x low; use LP x maybe not exactly. But interval ensures.
