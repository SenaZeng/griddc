import subprocess
code = open('solve_setup.py').read()
code = code.replace("""def connected_without(k):
    H=nx.MultiGraph()""", """def connected_without(k):
    H=nx.MultiGraph(); H.add_nodes_from(range(24))""")
code = code.replace("""        H.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(H)""", """        H.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(H)""")
open('solve_setup.py','w').write(code)
r=subprocess.run(['python','solve_setup.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-1500:])
