import numpy as np, json
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r'])
print('small d', [(i,x) for i,x in enumerate(d) if 0<abs(x)<1e-8][:20])
print('small r', [(i,x) for i,x in enumerate(r) if 0<abs(x)<1e-8][:20])