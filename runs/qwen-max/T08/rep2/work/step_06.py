import numpy as np, pandas as pd, json, pandapower as pp

sol = json.load(open('sol.json'))
M = np.load('M.npy'); load_b = np.load('load_b.npy'); G_b = np.load('G_b.npy')
limits = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
h = prof.sort_values('hour').h.values; T=24
lim = limits.normal_mw.values
Ltot=load_b.sum(); Gtot=G_b.sum()

net = pp.from_json('network.json')
net.gen.p_mw=0.0; net.sgen.p_mw=0.0
buses = sorted(net.bus.index.tolist())

def check(P, d, r, label):
    Pdc = P - np.array(d) + np.array(r)
    worst = -1e9; worstk=None
    maxviol = 0
    for t in range(T):
        p = G_b*(h[t]*Ltot+Pdc[t])/Gtot - h[t]*load_b
        p[22] -= Pdc[t]
        assert abs(p.sum())<1e-8
        net.load.p_mw=0.0
        for i,b in enumerate(buses):
            if abs(p[i])>0: pp.create_load(net, bus=b, p_mw=-p[i])
        pp.rundcpp(net)
        f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        net.load = net.load.iloc[:17].copy()
        ratio = np.abs(f)/lim
        if ratio.max()>worst: worst=ratio.max(); worstk=(limits.branch_id[ratio.argmax()], t+1)
        maxviol = max(maxviol, (np.abs(f)-lim).max())
    print(label, 'P=',P, 'max |f|/limit=',worst, 'at',worstk, 'max viol MW=',maxviol)
    # flexibility checks
    d=np.array(d); r=np.array(r)
    assert (d>=-1e-9).all() and (d<=0.3*P+1e-9).all()
    assert (r>=-1e-9).all() and (r<=0.15*P+1e-9).all()
    C=np.cumsum(d); R=np.cumsum(r)
    for t in range(T):
        Cl = C[t-4] if t>=4 else 0.0
        assert R[t] <= C[t]+1e-7 and R[t] >= Cl-1e-7, (t, R[t], C[t], Cl)
    assert abs(R[-1]-C[-1])<1e-7
    assert (Pdc>=-1e-9).all()
    print('  flexibility OK; Pdc range', Pdc.min(), Pdc.max())

check(sol['P_rigid'], [0]*24, [0]*24, 'RIGID')
check(sol['P_flex'], sol['d'], sol['r'], 'FLEX')