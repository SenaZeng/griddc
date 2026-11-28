import numpy as np, pandas as pd
fa=np.load('fa.npy'); fb=np.load('fb.npy')
limits=pd.read_csv('limits.csv'); lim=limits.normal_mw.values
h=pd.read_csv('load_profile.csv').h.values
df=pd.DataFrame({'br':limits.branch_id,'a':fa,'b':fb,'lim':lim})
print(df.to_string())
print('h min',h.min(),'argmin',h.argmin()+1)
j=9
print('line_9 at hmin: flow',fa[j]*0.48, 'beta',fb[j])
print('D where = -lim',(-152.467-fa[j]*0.48)/fb[j])
