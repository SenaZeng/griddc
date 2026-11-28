import numpy as np, pandas as pd
from scipy.optimize import linprog
dd = np.load('intervals.npz'); lo, hi = dd['lo'], dd['hi']
T=168; P=158.4
s = np.maximum(0, P - hi)
cap = np.maximum(0, np.minimum(0.15*P, hi - P))
print('S = sum s', s.sum(), 'count hours with s>0', (s>0).sum())
print('s values', np.round(np.sort(s[s>0]),3))
print('total cap', cap.sum(), 'cap>0 hours', (cap>0).sum())
print('hi', np.round(hi,2))
np.savez('need.npz', s=s, cap=cap)
