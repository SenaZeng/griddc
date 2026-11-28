code = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx

GEN = pd.read_csv('generators.csv'); LIM = pd.read_csv('limits.csv')
PTOT = GEN.p_max_mw.sum()
BASE = pp.from_json('network.json')
PBG = BASE.load.p_mw.sum(); BG = BASE.load.p_mw.values.copy()
NL, NT = len(BASE.line), len(BASE.trafo)
assert BASE.load.at[11,'bus']==13

def build():
    return pp.from_json('network.json')

def apply(net,x):
    k=(PBG+x)/PTOT
    net.gen['p_mw']=[GEN.at[i,'p_max_mw']*k for i in range(len(net.gen))]
    net.sgen['p_mw']=[GEN.at[len(net.gen)+i,'p_max_mw']*k for i in range(len(net.sgen))]
    net.ext_grid['p_mw']=[GEN.at[len(net.gen)+len(net.sgen)+i,'p_max_mw']*k for i in range(len(net.ext_grid))]
    net.load['p_mw']=BG.copy(); net.load.at[11,'p_mw']=BG[11]+x

def flows(net):
    pp.rundcpp(net, check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# branch list with keys
branches=[]
for i,r in BASE.line.iterrows(): branches.append(('line',i,r.from_bus,r.to_bus))
for i,r in BASE.trafo.iterrows(): branches.append(('trafo',i,r.hv_bus,r.lv_bus))
NB=len(branches)
assert NB==NL+NT==len(LIM)

G=nx.Graph()
for k,i,f,t in branches: G.add_edge(f,t,key=(k,i))

def connected(skip):
    H=nx.Graph()
    for k,i,f,t in branches:
        if (k,i)==skip: continue
        H.add_edge(f,t)
    return nx.number_connected_components(H)==1 and H.number_of_nodes()==len(BASE.bus)

def case_flows(skip):
    net=build()
    if skip is not None:
        k,i=skip; net[k].at[i,'in_service']=False
    apply(net,0.0); f0=flows(net)
    apply(net,1.0); f1=flows(net)
    return f0, f1-f0

# normal limits / emergency limits arrays
LN=[]; LE=[]
for k,i,f,t in branches:
    bid=('%s_%d'%(k,i))
    row=LIM[LIM.branch_id==bid].iloc[0]
    ln, le = row.normal_mw, row.emergency_mw
    if bid=='line_17': ln, le = 460.121, 552.145
    LN.append(ln); LE.append(le)
LN=np.array(LN); LE=np.array(LE)

lo, hi = 0.0, PTOT-PBG
cons=[]
def add_constraint(name,c,m,L):
    global lo,hi,cons
    # |c+m x| <= L
    if abs(m)<1e-12:
        ok = abs(c)<=L+1e-9
        cons.append((name,c,m,L,ok,None))
        return ok
    a=(-L-c)/m; b=(L-c)/m
    if a>b: a,b=b,a
    cons.append((name,c,m,L,True,(a,b)))
    lo=max(lo,a); hi=min(hi,b)
    return True

# normal case
f0,sl = case_flows(None)
print('base flows @x=0:'); 
for j,(k,i,f,t) in enumerate(branches):
    print('%s_%d  c=%.3f m=%.4f  Ln=%.3f  abs(c)=%.3f ratio=%.3f'%(k,i,f0[j],sl[j],LN[j],abs(f0[j]),abs(f0[j])/LN[j]))
infeas=[]
for j in range(NB):
    if not add_constraint('normal_%s_%d'%(branches[j][0],branches[j][1]), f0[j], sl[j], LN[j]): infeas.append(j)
print('after normal: lo=%.4f hi=%.4f'%(lo,hi))

skipped=[]
worst=[]
for br in branches:
    if not connected(br):
        skipped.append(br); print('skip (disconnects):',br); continue
    f0,sl = case_flows(br)
    for j in range(NB):
        if branches[j][:2]==br: continue
        if not add_constraint('N1_%s_%d_on_%s_%d'%(br[0],br[1],branches[j][0],branches[j][1]), f0[j], sl[j], LE[j]):
            infeas.append((br,j))
print('infeasible-constant constraints:',infeas)
print('lo=%.6f hi=%.6f'%(lo,hi))
binding=sorted([ (a,b,nm) for (nm,c,m,L,ok,ab) in cons if ab for a,b in [ab] if abs(b-hi)<1e-6 or abs(a-lo)<1e-6], key=lambda z:z[1])
for z in binding: print('binding',z)
json.dump({'lo':lo,'hi':hi},open('bounds.json','w'))
import pickle
pickle.dump((branches,LN,LE),open('meta.pkl','wb'))
'''
open('solve2.py','w').write(code)
import subprocess
r=subprocess.run(['python','solve2.py'],capture_output=True,text=True)
print(r.stdout[-6000:], r.stderr[-3000:])
