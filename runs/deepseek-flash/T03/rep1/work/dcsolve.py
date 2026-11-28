
import numpy as np, pandas as pd, pandapower as pp, json
from collections import defaultdict

def load_case():
    net = pp.from_json('network.json')
    gens = pd.read_csv('generators.csv')
    lim = pd.read_csv('limits.csv')
    lp = pd.read_csv('load_profile.csv')
    return net, gens, lim, lp

def element_map(net, gens):
    """map generators.csv rows to pandapower elements"""
    rows = []
    for i, r in gens.iterrows():
        gid = r.gen_id
        if gid.startswith('sgen_'):
            idx = int(gid.split('_')[1]); rows.append(('sgen', idx, int(r.bus), float(r.p_max_mw)))
        elif gid.startswith('gen_'):
            idx = int(gid.split('_')[1]); rows.append(('gen', idx, int(r.bus), float(r.p_max_mw)))
        elif gid.startswith('ext_grid_'):
            idx = int(gid.split('_')[-1]); rows.append(('ext_grid', idx, int(r.bus), float(r.p_max_mw)))
        else:
            raise ValueError(gid)
    return rows

def dispatch(net, gens, P, h=1.0):
    Ltot = net.load.p_mw.sum()*h
    Pm = gens.p_max_mw.sum()
    fac = (Ltot + P)/Pm
    for tab, idx, bus, pmax in element_map(net, gens):
        net[tab].loc[idx, 'p_mw'] = pmax*fac
    return fac

def set_loads(net, h):
    if not hasattr(net, '_p0'):
        net._p0 = net.load.p_mw.copy()
    net.load['p_mw'] = net._p0.values*h

def branch_data(net):
    pp.rundcpp(net) if False else None
    return None

def dcmodel(net, out_branch=None):
    """build B matrices from net._ppc (assumes a ppc was generated)"""
    ppc = net._ppc
    base = ppc['baseMVA']
    f = ppc['branch'][:,0].astype(int); t = ppc['branch'][:,1].astype(int)
    x = ppc['branch'][:,3].copy(); stat = ppc['branch'][:,10].astype(int).copy()
    nline = len(net.line)
    taps = []
    for i, r in net.trafo.iterrows():
        tap = 1.0
        if pd.notna(r.tap_pos) and pd.notna(r.tap_step_percent):
            tap = 1.0 + r.tap_pos*r.tap_step_percent/100.0
        taps.append(tap)
    x[nline:] = x[nline:]*np.array(taps)
    if out_branch is not None:
        stat[out_branch] = 0
    b = stat/np.where(x==0,1e-12,x)
    n = len(ppc['bus'])
    Cf = np.zeros((len(x), n)); Ct = np.zeros((len(x), n))
    Cf[np.arange(len(x)), f] = 1; Ct[np.arange(len(x)), t] = 1
    A = Cf - Ct
    Bbus = A.T @ (b[:,None]*A)
    return dict(base=base, f=f, t=t, b=b, A=A, Bbus=Bbus, n=n, stat=stat, x=x)

def solve_flows(m, inj_mw, ref=12):
    P = np.array(inj_mw, dtype=float)/m['base']
    n = m['n']; idx = [i for i in range(n) if i != ref]
    theta = np.zeros(n)
    theta[idx] = np.linalg.solve(m['Bbus'][np.ix_(idx,idx)], P[idx])
    return m['b']*(m['A']@theta)*m['base']

def injections(net, gens, P, h=1.0, add_dc=True):
    nbus = len(net.bus)
    inj = np.zeros(nbus)
    gbus = defaultdict(float)
    Pm = gens.p_max_mw.sum(); Ltot = net.load.p_mw.sum()*h
    fac = (Ltot+P)/Pm
    for tab, idx, bus, pmax in element_map(net, gens):
        gbus[bus] += pmax*fac
    for b, v in gbus.items():
        inj[b] += v
    for b, v in net.load.groupby('bus').p_mw.sum().items():
        inj[int(b)] -= v*h
    if add_dc:
        inj[1] -= P
    return inj
