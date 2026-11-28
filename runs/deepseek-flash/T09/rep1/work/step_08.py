import numpy as np, pandas as pd, json
A=np.load('A.npy'); ul=np.load('ul.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values
for t in [0,T-1] if False else [0,167]:
    pass
fl=np.outer(h,A)
ratio=np.abs(fl)/F
i=np.unravel_index(ratio.argmax(),ratio.shape)
print("max ratio at P=0:",ratio.max(),i, lim.branch_id[i[1]], h[i[0]], fl[i], F[i[1]])
print(pd.DataFrame({'A':A,'ul':ul,'F':F,'maxA_ratio':np.abs(A)/F}).to_string())