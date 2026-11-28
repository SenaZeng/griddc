import pandapower as pp, pandas as pd, numpy as np, copy, json
sol=np.load('solution_raw.npz', allow_pickle=True); P=sol['P']; Pdc=float(sol['Pdc']); gen_ids=list(sol['gen_ids'])
dispatch={gid:float(P[i]) for i,gid in enumerate(gen_ids)}
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv'); lim_map={r.branch_id:(r.normal_mw,r.emergency_mw) for _,r in limits.iterrows()}
net0=pp.from_json('network.json')
def apply(net):
    for i,row in gen_df.iterrows():
        gid=row.gen_id; val=dispatch[gid]
        if gid.startswith('gen_'): net.gen.at[int(gid.split('_')[1]),'p_mw']=val
        elif gid.startswith('sgen_'): net.sgen.at[int(gid.split('_')[1]),'p_mw']=val
    pp.create_load(net,1,p_mw=Pdc,name='dc')
    return net
for bid in ['line_7','line_8','line_0']:
    typ,idx=bid.split('_'); idx=int(idx)
    net=copy.deepcopy(net0)
    if typ=='line': net.line.at[idx,'in_service']=False
    else: net.trafo.at[idx,'in_service']=False
    apply(net); pp.rundcpp(net,trafo_model='pi',check_connectivity=False,init='flat')
    print('outage',bid,'ext',net.res_ext_grid.p_mw.iloc[0])
    for idx2 in net.line.index:
        f=net.res_line.at[idx2,'p_from_mw']; limit=lim_map[f'line_{idx2}'][1]
        if abs(f)>limit*0.9:
            print('  line',idx2,'flow',f,'lim',limit,'margin',limit-abs(f))
    for idx2 in net.trafo.index:
        f=net.res_trafo.at[idx2,'p_hv_mw']; limit=lim_map[f'trafo_{idx2}'][1]
        if abs(f)>limit*0.9:
            print('  trafo',idx2,'flow',f,'lim',limit,'margin',limit-abs(f))
