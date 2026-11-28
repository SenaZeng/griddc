# Final verification of answer.json exactly as written
import json, pandapower as pp, numpy as np
ans=json.load(open('answer.json')); D=ans['value']; disp=ans['dispatch']
meta=json.load(open('model_meta.json')); branches=meta['branches']
def make():
    net=pp.from_json('network.json')
    for gid,p in disp.items():
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=p
    pp.create_load(net,bus=1,p_mw=D)
    return net
net=make(); pp.rundcpp(net)
wb=max(abs(net.res_line.at[i,'p_from_mw'] if et=='line' else net.res_trafo.at[i,'p_hv_mw'])-nm for et,i,nm,em in branches)
wc=-1e9
for et,i,nm,em in branches:
    if f'{et}_{i}' in meta['skipped']: continue
    net=make(); net[et].at[i,'in_service']=False; pp.rundcpp(net)
    for et2,j,nm2,em2 in branches:
        if et2==et and j==i: continue
        f=abs(net.res_line.at[j,'p_from_mw'] if et2=='line' else net.res_trafo.at[j,'p_hv_mw'])
        wc=max(wc,f-em2)
print('worst base margin:',wb,' worst N-1 margin:',wc,' ext p:',make() and net.res_ext_grid.p_mw.iloc[0])
assert wb<1e-6 and wc<1e-6
print('OK')