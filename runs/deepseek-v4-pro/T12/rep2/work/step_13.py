import numpy as np, json
co=np.load('coeffs.npz')
branch_ids=co['branch_ids']; branch_types=co['branch_types']; branch_indices=co['branch_indices']; Lnorm=co['Lnorm']; Lemer=co['Lemer']
F_h1=co['F_h1']; F_x1=co['F_x1']; cont_types=co['cont_types']; cont_indices=co['cont_indices']; cont_Fh=co['cont_Fh']; cont_Fx=co['cont_Fx']
with open('intervals.json') as f: data=json.load(f)
hours=data['hours']; intervals=data['intervals']
# find for h=1 the constraints that determine ub
t=hours.index(1.0); h=1.0; ub=intervals[t][1]
# base
print('base constraints with abs(flow) near limit at ub')
for j in range(len(branch_ids)):
    flow=h*F_h1[j]+ub*F_x1[j]
    if abs(abs(flow)-Lnorm[j])<1e-6:
        print('base branch',branch_ids[j],'flow',flow,'limit',Lnorm[j])
print('contingency constraints near limit at ub')
for ci in range(len(cont_types)):
    typ=cont_types[ci]; idx=cont_indices[ci]
    for j in range(len(branch_ids)):
        if branch_types[j]==typ and branch_indices[j]==idx: continue
        flow=h*cont_Fh[ci,j]+ub*cont_Fx[ci,j]
        if abs(abs(flow)-Lemer[j])<1e-6:
            print('cont',typ,idx,'branch',branch_ids[j],'flow',flow,'limit',Lemer[j])
# Also identify max flow margins for base/cont at P
x=P
for j in range(len(branch_ids)):
    flow=h*F_h1[j]+x*F_x1[j]
    margin=Lnorm[j]-abs(flow)
    if margin<1:
        print('base near P',branch_ids[j],flow,margin)
for ci in range(len(cont_types)):
    typ=cont_types[ci]; idx=cont_indices[ci]
    for j in range(len(branch_ids)):
        if branch_types[j]==typ and branch_indices[j]==idx: continue
        flow=h*cont_Fh[ci,j]+x*cont_Fx[ci,j]
        margin=Lemer[j]-abs(flow)
        if margin<1:
            print('cont near P',typ,idx,branch_ids[j],flow,margin)