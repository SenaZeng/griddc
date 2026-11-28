import pandapower as pp, pandas as pd, numpy as np, json
net0 = pp.from_json('network.json')
h=1.0
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
Pmax_sum=gens.p_max_mw.sum(); L=h*net0.load.p_mw.sum()
idx8=net0.load.index[net0.load.bus==8][0]
def solve(x):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*net.load.p_mw.values
    net.load.at[idx8,'p_mw']+=x
    fac=(L+x)/Pmax_sum
    for _,r in gens.iterrows():
        gid=r.gen_id; p=r.p_max_mw*fac
        if gid.startswith('gen_'): net.gen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
    pp.rundcpp(net,check_connectivity=False)
    fl={}
    for i in range(len(net.line)): fl[f'line_{i}']=net.res_line.p_from_mw.values[i]
    for i in range(len(net.trafo)): fl[f'trafo_{i}']=net.res_trafo.p_hv_mw.values[i]
    return fl
f0=solve(0.0); f1=solve(1.0)
# linearity check at 200
f200=solve(200.0)
maxerr=max(abs(f200[b]-(f0[b]+(f1[b]-f0[b])*200)) for b in f0)
print("linearity maxerr", maxerr)
xs=[]
for _,r in limits.iterrows():
    b=r.branch_id; a=f0[b]; d=f1[b]-f0[b]; lim=r.normal_mw
    for sgn in (1,-1):
        # a + d x = sgn*lim
        if abs(d)>1e-12:
            xs.append(((sgn*lim-a)/d, b, sgn))
xs=[t for t in xs if t[0]>=0]
xs.sort()
print("lowest positive bounds:", xs[:3])
xopt=xs[0][0]
print("xopt", xopt)
f=solve(xopt)
viol=[]
for _,r in limits.iterrows():
    b=r.branch_id
    if abs(f[b])>r.normal_mw+1e-6: viol.append((b,f[b],r.normal_mw))
print("violations at xopt:", viol)
print("line_9 at xopt", f['line_9'])
# check rho
for _,r in limits.iterrows():
    b=r.branch_id
    print(b, round(f[b],3), r.normal_mw, round(abs(f[b])/r.normal_mw,4))
json.dump({"value": round(xopt,2)}, open('answer.json','w'))
print(open('answer.json').read())
