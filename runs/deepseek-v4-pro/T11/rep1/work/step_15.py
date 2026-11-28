import numpy as np, pandas as pd, json
coeff=np.load('flow_coeffs_t.npz')
limits=pd.read_csv('limits.csv'); load_profile=pd.read_csv('load_profile.csv')
h=load_profile['h'].values; T=len(h); P=158.4
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r']); q=P-d+r
base_norm=np.concatenate([coeff['base_norm_l'], coeff['base_norm_t']])
sens_norm=np.concatenate([coeff['sens_norm_l'], coeff['sens_norm_t']])
base_n1=np.concatenate([coeff['base_n1_l'], coeff['base_n1_t']], axis=1)
sens_n1=np.concatenate([coeff['sens_n1_l'], coeff['sens_n1_t']], axis=1)
valid=coeff['valid']
norm_lim=limits['normal_mw'].values; emerg_lim=limits['emergency_mw'].values
# normal margins
min_margin=1e9; active=[]
for t in range(T):
    flows=base_norm*h[t]+sens_norm*q[t]
    margins=norm_lim-np.abs(flows)
    m=margins.min(); j=margins.argmin()
    if m<min_margin: min_margin=m; active=[('normal',t+1,j,flows[j],norm_lim[j],m)]
    elif m<1e-5: active.append(('normal',t+1,j,flows[j],norm_lim[j],m))
print('normal min margin',min_margin)
# N-1 margins
min_margin=1e9; active=[]
for t in range(T):
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        flows=base_n1[k]*h[t]+sens_n1[k]*q[t]
        # exclude outaged branch
        margins=emerg_lim-np.abs(flows)
        margins[k]=1e9
        m=margins.min(); j=margins.argmin()
        if m<min_margin:
            min_margin=m; active=[('n1',k,t+1,j,flows[j],emerg_lim[j],m)]
        elif m<1e-5:
            active.append(('n1',k,t+1,j,flows[j],emerg_lim[j],m))
print('N-1 min margin',min_margin)
print('active constraints count <=1e-5',len(active))
for a in active[:30]: print(a)
print('negative margins?', [a for a in active if a[-1]<0][:5])