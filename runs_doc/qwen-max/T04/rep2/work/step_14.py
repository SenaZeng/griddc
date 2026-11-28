import numpy as np, json, pandas as pd
import pandapower as pp
sol=json.load(open('solution.json')); D=sol['D']; disp=sol['dispatch']
meta=json.load(open('model_meta.json')); branches=meta['branches']; L=meta['L']

def make_net(D):
    net=pp.from_json('network.json')
    for gid,p in disp.items():
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=p
    pp.create_load(net,bus=1,p_mw=D)
    return net

def check(net):
    pp.rundcpp(net)
    worst=-1e9; wk=None
    for et,idx,nm,em in branches:
        if et=='line':
            if not net.line.at[idx,'in_service']: continue
            f=abs(net.res_line.at[idx,'p_from_mw'])
        else:
            if not net.trafo.at[idx,'in_service']: continue
            f=abs(net.res_trafo.at[idx,'p_hv_mw'])
        lim = nm if getattr(net,'_base',False) else em
    return net

net=make_net(D)
pp.rundcpp(net)
print('ext_grid p:',net.res_ext_grid.p_mw.iloc[0])
print('balance: sum disp',sum(disp.values()),'load+D',L+D)
viol=[]
for et,idx,nm,em in branches:
    f=abs(net.res_line.at[idx,'p_from_mw'] if et=='line' else net.res_trafo.at[idx,'p_hv_mw'])
    if f>nm+1e-6: viol.append((f'{et}_{idx}',f,nm))
print('base violations:',viol)
worst_base=max((abs(net.res_line.at[idx,'p_from_mw'] if et=='line' else net.res_trafo.at[idx,'p_hv_mw'])-nm, f'{et}_{idx}') for et,idx,nm,em in branches)
print('worst base margin (neg=ok):',worst_base)

cv=[]; worst=(-1e9,None)
for et,idx,nm,em in branches:
    net=make_net(D)
    net[et].at[idx,'in_service']=False
    if f'{et}_{idx}' in meta['skipped']: continue
    pp.rundcpp(net)
    for et2,idx2,nm2,em2 in branches:
        if et2==et and idx2==idx: continue
        f=abs(net.res_line.at[idx2,'p_from_mw'] if et2=='line' else net.res_trafo.at[idx2,'p_hv_mw'])
        if f-em2>worst[0]: worst=(f-em2, f'cont {et}_{idx} on {et2}_{idx2}')
        if f>em2+1e-6: cv.append((f'{et}_{idx}->{et2}_{idx2}',f,em2))
    pe=net.res_ext_grid.p_mw.iloc[0]
    if abs(pe-disp['ext_grid_0'])>1e-6: print('ext mismatch in cont',et,idx,pe)
print('contingency violations:',cv)
print('worst contingency margin:',worst)