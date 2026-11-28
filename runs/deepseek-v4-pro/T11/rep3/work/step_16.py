import json, numpy as np
with open('answer.json') as f: ans=json.load(f)
d=np.array(ans['d']); r=np.array(ans['r'])
print('min d', d.min(), 'min r', r.min())
print('num neg d', (d<0).sum(), 'num neg r', (r<0).sum())
print('max abs neg', max(0, -d.min(), -r.min()))
