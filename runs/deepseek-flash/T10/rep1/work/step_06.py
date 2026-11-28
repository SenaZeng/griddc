import numpy as np, pandas as pd
A=np.load('A.npy'); B=np.load('B.npy'); M=np.load('M.npy')
lim=pd.read_csv('limits.csv'); lpc=pd.read_csv('load_profile.csv')
lims=lim.normal_mw.values; h=lpc.h.values; T=len(h)
# UB_j(t), LB_j(t)
# per branch: coef of x: B, flow = A*h + B*x
# upper: A*h + B*x <= lim ; lower: >= -lim
UB = np.where(B[:,None]>0, (lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,B[:,None],1),
              (-lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,1,B[:,None]))
LB = np.where(B[:,None]>0, (-lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,B[:,None],1),
              (lims[:,None]-np.outer(A,h))/np.where(B[:,None]>0,1,B[:,None]))
ub=UB.min(axis=0); lb=LB.max(axis=0)
iub=UB.argmin(axis=0); ilb=LB.argmax(axis=0)
np.save('ub.npy',ub); np.save('lb.npy',lb)
print("ub stats", ub.min(), ub.max(), "lb stats", lb.min(), lb.max())
print("P_rigid = min ub =", ub.min(), "argmin hour", h[ub.argmin()], lim.branch_id[iub[ub.argmin()]], " max lb", lb.max(), lim.branch_id[ilb[lb.argmax()]])
# which branches bind ub
import collections
print(collections.Counter(lim.branch_id[iub]).most_common())
print("h at ub min", np.sort(ub)[:10])
# relation of ub with h
df=pd.DataFrame({'h':h,'ub':ub,'lb':lb})
print(df.sort_values('ub').head(15).to_string())
print(df.sort_values('lb',ascending=False).head(10).to_string())
