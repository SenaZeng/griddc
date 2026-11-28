import pickle, numpy as np
coeff=pickle.load(open('coeff.pkl','rb'))
f0,d,bs = coeff['line_8']
i = bs.index('line_0')
val = (168.529 - f0[i])/d[i]
print(repr(f0[i]), repr(d[i]), repr(val))
# also second-order check: recompute with two D values in that contingency (nonlinear check)
