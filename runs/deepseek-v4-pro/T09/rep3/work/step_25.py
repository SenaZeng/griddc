import numpy as np, pandas as pd
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
# A,B for branch0 from earlier: A0=5.76802, B0=-0.43 (approx)
# Let's recompute exact quickly using saved lp_data maybe
data=np.load('lp_data.npz')
A=data['A']; B=data['B']; lim=data['lim']; h=data['h']
P_hi=372.2955762363828
# find max margin at P_hi
margins=[]; 
for t in range(len(h)):
    for j in range(len(lim)):
        val=abs(h[t]*A[j]+P_hi*B[j])-lim[j]
        margins.append((val,t,j,h[t],A[j],B[j],lim[j]))
margins.sort(reverse=True)
for m in margins[:5]:
    print(m)
# compute P_hi exact from binding constraint branch0 t148: B0<0, upper constraint? For branch0 A0 positive, B0 negative. Flow = h*A + B*P. At P, flow decreases. Binding likely negative limit: h*A + B*P = -lim. So P=( -lim - h*A)/B.
j=0; t=148
print('formula', (-lim[j]-h[t]*A[j])/B[j])
print('flow at P_hi', h[t]*A[j]+P_hi*B[j], 'lim', lim[j])
