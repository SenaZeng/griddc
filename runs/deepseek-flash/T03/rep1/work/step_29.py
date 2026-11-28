code = open('opt.py').read()
code = code.replace("    g2 = nx.Graph(); \n", "    g2 = nx.Graph(); g2.add_nodes_from(range(nbus))\n")
open('opt.py','w').write(code)
exec(compile(code,'opt.py','exec'))
