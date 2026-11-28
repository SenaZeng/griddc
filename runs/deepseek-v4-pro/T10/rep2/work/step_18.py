import numpy as np
sol=np.load('lp_solution.npz'); b=np.load('bounds.npz')
P=float(sol['P'][0]); x=sol['x']; ub=b['ub']; lb=b['lb']; d=sol['d']; r=sol['r']
T=len(ub)
print('hours x near ub', (np.abs(x-ub)<1e-6).sum())
print('hours x near lb', (np.abs(x-lb)<1e-6).sum())
C=np.cumsum(d); R=np.cumsum(r)
print('final diff', C[-1]-R[-1])
print('backlog active R=C? hours', (np.abs(R-C)<1e-6).sum())
# delay constraints: C_{t-6} <= R_t. compute slack
C6=np.concatenate([np.zeros(6), C[:-6]])
slack=R-C6
print('delay min slack', slack.min(), 'hours near zero', (np.abs(slack)<1e-6).sum())
print('total d', d.sum(), 'cap', 0.001*P*T)
print('d near upper', (np.abs(d-0.3*P)<1e-6).sum(), 'r near upper', (np.abs(r-0.15*P)<1e-6).sum())
