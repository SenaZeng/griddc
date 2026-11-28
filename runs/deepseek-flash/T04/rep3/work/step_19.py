import numpy as np, pandas as pd, pandapower as pp, copy, json
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
x=np.load('x3.npy'); NG=len(gens)
disp_raw={gid: float(v) for gid,v in zip(gens.gen_id,x[:NG])}
disp={k: round(v,4) for k,v in disp_raw.items()}
dc=round(float(x[NG]),4)
print('dc',dc,'sum disp',sum(disp.values()),'load',net.load.p_mw.sum(), 'balance ok', abs(sum(disp.values())-net.load.p_mw.sum()-dc)<1e-6)
for gid,v in disp.items():
    pm=float(gens.loc[gens.gen_id==gid,'p_max_mw'].iloc[0])
    assert -1e-9<=v<=pm+1e-9, (gid,v,pm)
norm=limits.normal_mw.values; emer=limits.emergency_mw.values
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
def set_disp(netc):
    for j,gid in enumerate(gens.gen_id):
        if gid.startswith('gen_'): netc.gen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
        elif gid.startswith('sgen_'): netc.sgen.at[int(gid.split('_')[1]),'p_mw']=disp[gid]
        else: netc.ext_grid.at[0,'p_mw_placeholder']=0
    netc.load.at[1,'p_mw']=netc.load.at[1,'p_mw']+dc
    return netc
netc=set_disp(copy.deepcopy(net)); pp.rundcpp(netc)
f=np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])
print('base max ratio', (np.abs(f)/norm).max(), 'ext_grid out', netc.res_ext_grid.p_mw.values[0], 'target', disp['ext_grid_0'])
worst=[]
for br in branches:
    netd=set_disp(copy.deepcopy(net)); kind,idx=br
    (netd.line if kind=='line' else netd.trafo).at[idx,'in_service']=False
    try: pp.rundcpp(netd)
    except Exception as e:
        print('skip (islanding)',br); continue
    fd=np.concatenate([netd.res_line.p_from_mw.values, netd.res_trafo.p_hv_mw.values])
    m=np.ones(len(branches),bool); m[branches.index(br)]=False
    r=(np.abs(fd)/emer)[m]
    worst.append((r.max(),br))
worst.sort(reverse=True)
print('contingency worst ratios:', worst[:5])
json.dump({"value": dc, "dispatch": disp}, open('answer.json','w'), indent=1)
print(open('answer.json').read()[:300])
