import pandas as pd, numpy as np, json
A=pd.read_csv('coeff_A.csv', index_col=0)
B=pd.read_csv('coeff_B.csv', index_col=0)
limits=pd.read_csv('limits.csv')
branch_ids=list(limits.branch_id)
lim_norm=dict(zip(limits.branch_id, limits.normal_mw))
lim_emerg=dict(zip(limits.branch_id, limits.emergency_mw))
states=list(A.index)
# determine outage key per state
def branch_key(bid):
    if bid.startswith('line_'): return ('line', int(bid.split('_')[1]))
    return ('trafo', int(bid.split('_')[1]))
state_outage={s: None if s=='base' else branch_key(s) for s in states}

load=pd.read_csv('load_profile.csv')
hvals=load.h.values
P=158.4
rows=[]
for t,h in enumerate(hvals):
    lb=-1e9; ub=1e9
    lb_info=''; ub_info=''
    for s in states:
        for bid in branch_ids:
            if state_outage[s] is not None and state_outage[s]==branch_key(bid):
                continue
            a=A.loc[s,bid]; b=B.loc[s,bid]
            lim = lim_norm[bid] if s=='base' else lim_emerg[bid]
            # a*h + b*q <= lim; and >= -lim
            if b>1e-12:
                u = (lim - a*h)/b
                l = (-lim - a*h)/b
                if u<ub: ub=u; ub_info=f'{s}:{bid}'
                if l>lb: lb=l; lb_info=f'{s}:{bid}'
            elif b<-1e-12:
                u = (-lim - a*h)/b
                l = (lim - a*h)/b
                if u<ub: ub=u; ub_info=f'{s}:{bid}'
                if l>lb: lb=l; lb_info=f'{s}:{bid}'
            else:
                if not (-lim-1e-9 <= a*h <= lim+1e-9):
                    print('infeas indep', t,s,bid,a*h,lim)
    rows.append((t+1,h,lb,ub,lb_info,ub_info))
res=pd.DataFrame(rows, columns=['hour','h','lb','ub','lb_info','ub_info'])
pd.set_option('display.max_rows',200)
print(res.to_string())
print('min ub', res.ub.min(), 'at', res.loc[res.ub.idxmin()])
print('max lb', res.lb.max(), 'at', res.loc[res.lb.idxmax()])
print('P*0.7', P*0.7, 'P*1.15', P*1.15)
print('any ub<110.88?', (res.ub < P*0.7-1e-9).any(), 'any lb>182.16?', (res.lb > P*1.15+1e-9).any())
print('any lb>ub?', (res.lb>res.ub+1e-9).any())
res.to_csv('q_bounds.csv', index=False)
