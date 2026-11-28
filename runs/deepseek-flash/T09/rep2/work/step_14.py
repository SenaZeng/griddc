import numpy as np, pandas as pd, pandapower as pp
A=np.load('A.npy'); x=np.load('xflex.npy')
net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus,net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus,gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values
print('line_0: A1=%.4f B1=%.4f L=%.3f'%(A1[0],B1[0],L[0]))
for i in range(38):
    print(i, lim.branch_id[i], 'A1=%.2f'%A1[i], 'B1=%.4f'%B1[i], 'L=%.1f'%L[i], 'u_max_at_h1=%.2f'%((L[i]-A1[i])/B1[i] if B1[i]!=0 else np.nan))
