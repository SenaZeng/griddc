import numpy as np
d=np.load('coeffs.npz')
C=d['C']; D=d['D']; normal=d['normal']; L0=float(d['L0']); S=float(d['S']); h=d['h']
T=len(h)
def interval(P):
    low=np.full(T, 0.7*P)
    high=np.full(T, 1.15*P)
    # capacity high
    high=np.minimum(high, S - h*L0)
    for k in range(len(C)):
        c=C[k]; dd=D[k]; n=normal[k]
        if dd>1e-12:
            lb=(-n - c*h)/dd
            ub=( n - c*h)/dd
        elif dd<-1e-12:
            lb=( n - c*h)/dd
            ub=(-n - c*h)/dd
        else:
            continue
        low=np.maximum(low, lb)
        high=np.minimum(high, ub)
    return low, high
for P in [205.2131, 220, 250, 300, 330]:
    low, high = interval(P)
    infeas=(low>high+1e-9)
    below=(P > high+1e-9) # need q<P (defer)
    above=(P < low-1e-9) # need q>P (recover)
    print('P',P,'infeas',infeas.sum(),'need defer hours',below.sum(),'need recover hours',above.sum())
    if below.sum():
        idx=np.where(below)[0]
        print(' defer first idx', idx[:10], 'h', h[idx[:10]])
        print(' high at first', high[idx[:10]], 'P',P)
    if above.sum():
        idx=np.where(above)[0]
        print(' rec first idx', idx[:10], 'h', h[idx[:10]])
        print(' low at first', low[idx[:10]], 'P',P)
    # amount of required min deferral/recovery if just meet intervals for infeasible
    if below.sum():
        total_def = np.sum(P - high[below])
        print(' total min def at hours below (if q=high)', total_def)
    if above.sum():
        total_rec = np.sum(low[above] - P)
        print(' total min rec at hours above (if q=low)', total_rec)
    print('eps P T', 0.001*P*T)
