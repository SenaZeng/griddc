src = r'''
import numpy as np, pandas as pd, pickle
d=np.load('d_raw.npy'); r=np.load('r_raw.npy'); P=158.4; T=168
hi=np.load('hi.npy')
print('sum forced deficit', np.sum(np.maximum(0,P-hi)))
print('sum d', d.sum())
x = P-d+r
print('worst violation of hi:', np.max(x-hi))
print('min x', x.min(), 'max x', x.max())
np.save('x.npy',x)
'''
open('v1.py','w').write(src); exec(compile(src,'v1.py','exec'))
