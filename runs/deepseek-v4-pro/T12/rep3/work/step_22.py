import numpy as np
s=np.load('schedule.npz')
d=s['d']; r=s['r']; x=s['x']; phi=float(s['phi'])
P=157.3; rmax=0.15*P
# print hours where d>0.1 or r>0.1
for i in range(168):
    if d[i]>0.01 or r[i]>0.01:
        print(i+1, 'd', round(d[i],3), 'r', round(r[i],3), 'x', round(x[i],3))
