import numpy as np, pandas as pd, json
coeff=np.load('flow_coeffs_t.npz')
limits=pd.read_csv('limits.csv'); load_profile=pd.read_csv('load_profile.csv')
h=load_profile['h'].values; P=158.4; T=168
ans=json.load(open('answer_eps_1e-06.json'))
d=np.array(ans['d']); r=np.array(ans['r']); q=P-d+r
base_norm=np.concatenate([coeff['base_norm_l'],coeff['base_norm_t']]); sens_norm=np.concatenate([coeff['sens_norm_l'],coeff['sens_norm_t']])
base_n1=np.concatenate([coeff['base_n1_l'],coeff['base_n1_t']],axis=1); sens_n1=np.concatenate([coeff['sens_n1_l'],coeff['sens_n1_t']],axis=1)
valid=coeff['valid']; norm_lim=limits['normal_mw'].values; emerg_lim=limits['emergency_mw'].values
min_m=1e9; active=[]
for t in range(T):
    flows=base_norm*h[t]+sens_norm*q[t]; m=(norm_lim-np.abs(flows)).min()
    if m<min_m: min_m=m
for t in range(T):
    for k in range(base_n1.shape[0]):
        if not valid[k]: continue
        flows=base_n1[k]*h[t]+sens_n1[k]*q[t]
        margins=emerg_lim-np.abs(flows); margins[k]=1e9
        m=margins.min()
        if m<min_m: min_m=m; active=[(k,t+1,margins.argmin(),m)]
        elif m<1e-5: active.append((k,t+1,margins.argmin(),m))
print('eps plan coeff min margin',min_m)
print('active <=1e-5',active[:10])
print('sum',d.sum(),r.sum())