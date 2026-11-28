import pandapower as pp
import pandas as pd, numpy as np, copy, time, json

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
orig_load=net0.load.p_mw.copy()
total_pmax=gen_df.p_max_mw.sum()

def parse_id(s):
    parts=s.split('_')
    if parts[0]=='ext': return 'ext_grid', int(parts[2])
    return parts[0], int(parts[1])

def set_case(net, h, q):
    net.load['p_mw'] = h * orig_load.values
    mask = net.load.bus==6
    net.load.loc[mask, 'p_mw'] += q
    total_load = h * orig_load.sum() + q
    for _,row in gen_df.iterrows():
        p = row.p_max_mw / total_pmax * total_load
        typ,j = parse_id(row.gen_id)
        if typ=='gen': net.gen.at[j,'p_mw'] = p
        elif typ=='sgen': net.sgen.at[j,'p_mw'] = p
        elif typ=='ext_grid': net.ext_grid.at[j,'p_mw'] = p
    return net

def get_flows(net):
    lf=net.res_line['p_from_mw'].values.astype(float)
    tf=net.res_trafo['p_hv_mw'].values.astype(float)
    return lf, tf

# branch list order from limits.csv
branches=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'):
        typ='line'; idx=int(bid.split('_')[1])
    else:
        typ='trafo'; idx=int(bid.split('_')[1])
    branches.append((typ,idx,bid))

# baseline normal
def run_case(net, line_out=None, trafo_out=None):
    n=copy.deepcopy(net)
    if line_out is not None: n.line.at[line_out,'in_service']=False
    if trafo_out is not None: n.trafo.at[trafo_out,'in_service']=False
    pp.rundcpp(n, trafo_model='pi', calculate_voltage_angles=True)
    return get_flows(n)

t0=time.time()
# normal base and sens
net_base=set_case(copy.deepcopy(net0),1.0,0.0)
pp.rundcpp(net_base, trafo_model='pi', calculate_voltage_angles=True)
base_norm_l,base_norm_t=get_flows(net_base)
net_sens=set_case(copy.deepcopy(net0),0.0,1.0)
pp.rundcpp(net_sens, trafo_model='pi', calculate_voltage_angles=True)
sens_norm_l,sens_norm_t=get_flows(net_sens)
print('normal time', time.time()-t0)

# Precompute N-1 flows
n_lines=len(net0.line); n_trafos=len(net0.trafo)
# arrays for each branch outage (index over branch list)
base_n1_l=np.zeros((len(branches), n_lines))
base_n1_t=np.zeros((len(branches), n_trafos))
sens_n1_l=np.zeros((len(branches), n_lines))
sens_n1_t=np.zeros((len(branches), n_trafos))
valid=np.ones(len(branches), dtype=bool)
skip_bids=set(['line_9']) # disconnecting, will set invalid but still maybe compute? skip

t0=time.time()
for k,(typ,idx,bid) in enumerate(branches):
    if bid in skip_bids:
        valid[k]=False
        continue
    lo=idx if typ=='line' else None
    to=idx if typ=='trafo' else None
    n1=copy.deepcopy(net0)
    if lo is not None: n1.line.at[lo,'in_service']=False
    if to is not None: n1.trafo.at[to,'in_service']=False
    n1b=set_case(copy.deepcopy(n1),1.0,0.0)
    pp.rundcpp(n1b, trafo_model='pi', calculate_voltage_angles=True)
    lf,tf=get_flows(n1b)
    base_n1_l[k]=lf; base_n1_t[k]=tf
    n1s=set_case(copy.deepcopy(n1),0.0,1.0)
    pp.rundcpp(n1s, trafo_model='pi', calculate_voltage_angles=True)
    lf,tf=get_flows(n1s)
    sens_n1_l[k]=lf; sens_n1_t[k]=tf
    if (k+1)%10==0: print('done',k+1,'time',time.time()-t0)
print('total N-1 time', time.time()-t0)
# Save
np.savez('flow_coeffs.npz',
         base_norm_l=base_norm_l, base_norm_t=base_norm_t,
         sens_norm_l=sens_norm_l, sens_norm_t=sens_norm_t,
         base_n1_l=base_n1_l, base_n1_t=base_n1_t,
         sens_n1_l=sens_n1_l, sens_n1_t=sens_n1_t,
         valid=valid)
print('saved')
print('valid count', valid.sum())