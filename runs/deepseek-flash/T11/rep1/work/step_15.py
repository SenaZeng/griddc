src = r'''
import numpy as np
d=np.load('d_raw.npy'); r=np.load('r_raw.npy'); hi=np.load('hi.npy'); lo=np.load('lo.npy'); P=158.4
x=P-d+r
np.set_printoptions(precision=2, suppress=True, linewidth=200)
print('h  hi-P   lo-P   d     r     x-P')
for t in range(0,60):
    print('%3d %7.2f %8.2f %6.2f %6.2f %7.2f'%(t+1,hi[t]-P,lo[t]-P,d[t],r[t],x[t]-P))
'''
open('v2.py','w').write(src); exec(compile(src,'v2.py','exec'))
