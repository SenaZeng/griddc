import numpy as np, json
from scipy.optimize import linprog
d_ = json.load(open('intervals.json'))
lo = np.array(d_['lo']); hi = np.array(d_['hi']); T = 24
# vars: x = [P, d0..d23, c0..c23]
n = 1 + 2*T
iP = 0; iD = lambda t: 1+t; iC = lambda t: 1+T+t
Aub = []; bub = []
def row(): return np.zeros(n)
for t in range(T):
    r = row(); r[iD(t)] = 1; r[iP] = -0.30; Aub.append(r); bub.append(0)
    r = row(); r[iC(t)] = 1; r[iP] = -0.15; Aub.append(r); bub.append(0)
    r = row(); r[iP] = 1; r[iD(t)] = -1; r[iC(t)] = 1; Aub.append(r); bub.append(hi[t])
    r = row(); r[iP] = -1; r[iD(t)] = 1; r[iC(t)] = -1; Aub.append(r); bub.append(-lo[t])
# no catch-up of future tasks (prefix)
for t in range(T):
    r = row()
    for s in range(t+1):
        r[iC(s)] += 1; r[iD(s)] -= 1
    Aub.append(r); bub.append(0)
# deadline windows: tasks deferred in [a,b] must be caught up within [a, min(b+4,T-1)]
for a in range(T):
    for b in range(a, T):
        r = row()
        for s in range(a, b+1): r[iD(s)] += 1
        for s in range(a, min(b+4, T-1)+1): r[iC(s)] -= 1
        Aub.append(r); bub.append(0)
# end balance
Aeq = np.zeros((1,n))
for t in range(T):
    Aeq[0, iD(t)] = 1; Aeq[0, iC(t)] = -1
beq = [0]
cobj = np.zeros(n); cobj[iP] = -1
res = linprog(cobj, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq, b_eq=beq,
              bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P = res.x[iP]; d = res.x[1:1+T]; c = res.x[1+T:]
p = P - d + c
print('P =', P)
print('hour  p_t  lo  hi  d  c')
for t in range(T):
    print(t+1, round(p[t],4), round(lo[t],4), round(hi[t],4), round(d[t],4), round(c[t],4))
# verify FIFO backlog feasibility explicitly by simulation
backlog = []  # list of [amount, deadline_hour]
for t in range(T):
    # catch up c[t] FIFO from backlog (including tasks deferred this hour)
    if d[t] > 1e-9: backlog.append([d[t], t+4])
    need = c[t]
    while need > 1e-9:
        assert backlog, f'hour {t}: catching up without backlog'
        take = min(need, backlog[0][0])
        backlog[0][0] -= take; need -= take
        if backlog[0][0] < 1e-9: backlog.pop(0)
    # check deadlines: any backlog item with deadline == t must be empty
    for amt, dl in backlog:
        assert dl > t or amt < 1e-9, f'deadline violated at hour {t}'
assert not backlog or all(a < 1e-9 for a,_ in backlog)
print('FIFO simulation OK')
json.dump({'P': float(P), 'p': p.tolist(), 'd': d.tolist(), 'c': c.tolist()}, open('flex_solution.json','w'))