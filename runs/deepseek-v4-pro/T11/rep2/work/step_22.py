import json, numpy as np
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r'])
print(len(d), len(r))
print('finite', np.isfinite(d).all(), np.isfinite(r).all())
print('sum d', d.sum())
print('any neg', (d<0).any(), (r<0).any())
print('max d', d.max(), 'max r', r.max())
