import pickle, pandas as pd, numpy as np

with open('coeffs_v2.pkl','rb') as f: coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv'); profile=pd.read_csv('load_profile.csv')
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict(); e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()
normal_cons=[]; n1_cons=[]
for b in branch_ids:
    typ,idx=b.split('_')[0],int(b.split('_')[1])
    bg=coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc=coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    normal_cons.append((b,bg,dc,n_limits[b]))
for j,conn in zip(branch_ids,connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ,idx=b.split('_')[0],int(b.split('_')[1])
        bg=out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc=out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        n1_cons.append((j,b,bg,dc,e_limits[b]))

def interval(h):
    L=-np.inf; U=np.inf
    for b,bg,dc,lim in normal_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for j,b,bg,dc,lim in n1_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    if L>U+1e-9: return None
    return L,U
P=157.3; rmax=0.15*P
hours=profile['h'].values
slacks=[]
for t,h in enumerate(hours,1):
    r=interval(h); L,U=r
    slack=U-P
    slacks.append(slack)
slacks=np.array(slacks)
print('min slack', slacks.min(), 'at', np.argmin(slacks)+1)
print('min positive slack', slacks[slacks>0].min(), 'at', np.where(slacks==slacks[slacks>0].min())[0]+1)
print('max deficit P-U', (P-hours*0).max(), 'max deficit actual', (-slacks).max(), 'at', np.argmax(-slacks)+1)
print('deficit hours count', (slacks<0).sum())
print('deficit hours', [(i+1,round(hours[i],4),round(slacks[i],3)) for i in range(168) if slacks[i]<0])
print('positive slack < rmax hours', [(i+1,round(hours[i],4),round(slacks[i],3)) for i in range(168) if 0<slacks[i]<rmax])
