cat > solve_setup.py << 'EOF'
import pandapower as pp, numpy as np, pandas as pd, pickle, networkx as nx
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF

def run(out=None):
    net=pp.from_json('network.json'); net._ppc=None
    if out is not None:
        if out<33: net.line.at[out,'in_service']=False
        else: net.trafo.at[out-33,'in_service']=False
    pp.rundcpp(net)
    return net

def ptdf_from(ppc):
    bus=ppc['bus']; branch=ppc['branch']
    Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
    Bbus=Bbus.toarray(); Bf=Bf.toarray()
    ref=np.where(bus[:,BUS_TYPE]==REF)[0]; n=bus.shape[0]
    ns=[i for i in range(n) if i not in ref]
    Bred=Bbus[np.ix_(ns,ns)]
    PTDF=np.zeros((branch.shape[0],n))
    for i in ns:
        rhs=np.zeros(len(ns)); rhs[ns.index(i)]=1.0
        va=np.linalg.solve(Bred,rhs)
        Va=np.zeros(n); Va[ns]=va
        PTDF[:,i]=Bf@Va
    return PTDF,np.array(Pfinj),np.array(Pbusinj),branch,ref

net=run()
gen=pd.read_csv('generators.csv')
lim=pd.read_csv('limits.csv')
Gmax=gen.p_max_mw.sum()
pmax_bus=np.zeros(24)
for _,r in gen.iterrows(): pmax_bus[int(r.bus)]+=r.p_max_mw
u=pmax_bus/Gmax
loadvec=np.zeros(24)
for _,r in net.load.iterrows(): loadvec[int(r.bus)]+=r.p_mw*r.scaling
Ltot=loadvec.sum()
e7=np.zeros(24); e7[7]=1.0
print('Gmax',Gmax,'Ltot',Ltot,'u',u, 'sum pmax bus',pmax_bus.sum())

# connectivity graph for islanding
G=nx.MultiGraph()
for i,r in net.line.iterrows(): G.add_edge(int(r.from_bus),int(r.to_bus),key=('line',i))
for i,r in net.trafo.iterrows(): G.add_edge(int(r.hv_bus),int(r.lv_bus),key=('trafo',i))

def connected_without(k):
    H=nx.MultiGraph()
    for i,r in net.line.iterrows():
        if k==i: continue
        H.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if k==33+i: continue
        H.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(H)

scen=[]
branches=lim.branch_id.tolist()
def build(scen_id,out,limitcol):
    n2=run(out=out)
    PT,Pf,Pb,br,ref=ptdf_from(n2._ppc)
    A=PT@(u-loadvec/Ltot); B=PT@(u-e7); C=Pf-PT@Pb
    return dict(id=scen_id,out=out,limitcol=limitcol,A=A,B=B,C=C)

scen.append(build('base',None,'normal_mw'))
skipped=[]
for k in range(38):
    if not connected_without(k):
        skipped.append(branches[k]); continue
    scen.append(build(branches[k],k,'emergency_mw'))
print('scenarios',len(scen),'skipped',skipped)
pickle.dump(dict(scen=scen,branches=branches,Gmax=Gmax,loadvec=loadvec,Ltot=Ltot,
                 lim=lim.to_dict('list')),open('setup.pkl','wb'))
EOF
python solve_setup.py