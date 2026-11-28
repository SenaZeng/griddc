import numpy as np, pandas as pd, collections
ub=np.load('ub.npy'); lb=np.load('lb.npy'); lpc=pd.read_csv('load_profile.csv'); h=lpc.h.values
A=np.load('A.npy'); B=np.load('B.npy'); lim=pd.read_csv('limits.csv'); lims=lim.normal_mw.values
# identify binding branches for ub
UB = np.where(B[:,None]>0, (lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,B[:,None],1),
              (-lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,1,B[:,None]))
iub=UB.argmin(axis=0)
print(collections.Counter(lim.branch_id[iub]).most_common())
for j in np.unique(iub):
    print(lim.branch_id[j], "A=",A[j],"B=",B[j],"lim=",lims[j])
print("distinct ub quantiles", np.percentile(ub,[0,1,5,25,50,75,95,99,100]))
u,cnt=np.unique(np.round(ub,6),return_counts=True)
print(len(u))
print(pd.DataFrame({'ub':u,'cnt':cnt}).to_string())
