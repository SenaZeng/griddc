import json, numpy as np
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r'])
print('len',len(d),len(r))
print('min d',d.min(),'max d',d.max())
print('min r',r.min(),'max r',r.max())
neg_d=np.where(d<-1e-12)[0]; neg_r=np.where(r<-1e-12)[0]
print('neg_d count',len(neg_d),neg_d[:10],d[neg_d[:10]])
print('neg_r count',len(neg_r),neg_r[:10],r[neg_r[:10]])
print('sum',d.sum(),r.sum())
print('first 10 d',d[:10])
print('first 10 r',r[:10])