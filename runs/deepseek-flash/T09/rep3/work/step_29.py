import pandas as pd, numpy as np
x=np.load('opt_sol2.npy'); T=168
P=x[0]; d=x[1:1+T]; r=x[1+T:]
lp=pd.read_csv('load_profile.csv'); h=lp.h.values
Smin=np.load('Smin2.npy'); Smax=np.load('Smax2.npy'); Ltot=2707.5
S=h*Ltot+P-d+r
for t in range(140,168):
    print(t+1, round(h[t],3), 'S',round(S[t],1),'Smax',round(Smax[t],1),'gap',round(Smax[t]-S[t],2),'d',round(d[t],3),'r',round(r[t],3),'pdc',round(P-d[t]+r[t],2),'C',round(d[:t+1].sum(),1),'R',round(r[:t+1].sum(),1))
