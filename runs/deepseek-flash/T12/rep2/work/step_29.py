src=open('solve.py').read()
old="""for c in branches:
    G2 = MG.copy(); G2.remove_edge(*c[0:1] and [], key=c) if False else None
    G2 = MG.copy(); G2.remove_edge(c[2-2] if False else (net0.line.loc[c[1]].from_bus if c[0]=='line' else net0.trafo.loc[c[1]].hv_bus),
                                   net0.line.loc[c[1]].to_bus if c[0]=='line' else net0.trafo.loc[c[1]].lv_bus, key=c)
    if nx.is_connected(G2):          # disconnected cases are not considered
        H[f'{c[0]}_{c[1]}'] = Hmat(nbase, idx, c)"""
new="""for typ, k in branches:
    row = net0.line.loc[k] if typ == 'line' else net0.trafo.loc[k]
    fb, tb = (row.from_bus, row.to_bus) if typ == 'line' else (row.hv_bus, row.lv_bus)
    G2 = MG.copy(); G2.remove_edge(fb, tb, key=(typ, k))
    if nx.is_connected(G2):          # outages that split the network are not considered
        H[f'{typ}_{k}'] = Hmat(nbase, idx, (typ, k))"""
assert old in src
open('solve.py','w').write(src.replace(old,new))
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))
print(open('answer.json').read())