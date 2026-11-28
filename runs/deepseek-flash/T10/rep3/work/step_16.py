import numpy as np, json, scipy.sparse as sp
from scipy.optimize import linprog
import pandapower as pp, pandas as pd

np.save('dummy.npy',np.array([0]))
x=np.load('res_x.npy'); T=8736
h=np.load('h_arr.npy'); hi=np.load('hi.npy'); lo=np.load('lo.npy')
f1=np.load('f1.npy'); f2=np.load('f2.npy')
lim=pd.read_csv('limits.csv').normal_mw.values
d=x[:T]; r=x[T:2*T]; e=x[2*T:3*T]; P=x[-1]
xx=P-d+r
F=h[:,None]*f1[None,:]+xx[:,None]*f2[None,:]
print('flex: max |flow|/limit =',(np.abs(F)/lim).max())
print('sum d',d.sum(),'cap',0.001*T*P, 'x>=0', xx.min(),'x<=hi',(xx-hi).max())
print('P flex',P,'P rigid',hi.min())
ans={"value":round(float(P),6),"rigid_value":round(float(hi.min()),6)}
open('answer.json','w').write(json.dumps(ans))
print(ans, open('answer.json').read())