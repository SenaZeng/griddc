import numpy as np, pandas as pd, json
coeff=np.load('flow_coeffs_t.npz')
limits=pd.read_csv('limits.csv'); load_profile=pd.read_csv('load_profile.csv')
h=load_profile['h'].values; P=158.4; T=168
ans=json.load(open('answer_eps_1e-05.json'))
d=np.array(ans['d']); r=np.array(ans['r']); q=P-d+r
base_norm=np.concatenate([coeff['base_norm_l'],coeff['base_norm_t']]); sens_norm=np.concatenate([coeff['sens_norm_l'],coeff['sens_norm_t']])
base_n1=np.concatenate([coeff['base_n1_l'],coeff['base_n1_t']],axis=1); sens_n1=np.concatenate([coeff['sens_n1_l'],coeff['sens_n1_t']],axis=1)
valid=coeff['valid']; norm_lim=limits['normal_mw'].values; emerg_lim=limits['emergency_mw'].values
min_m=1e9
for t in range(T):
    flows=base_norm*h[t]+sens_norm*q[t]; m=(norm_lim-np.abs(flows)).min(); min_m=min(min_m,m)
for t in range(T):
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        flows=base_n1[k]*h[t]+sens_n1[k]*q[t]; margins=emerg_lim-np.abs(flows); margins[k]=1e9
        min_m=min(min_m,margins.min())
print('eps 1e-5 coeff min margin',min_m,'sum',d.sum())