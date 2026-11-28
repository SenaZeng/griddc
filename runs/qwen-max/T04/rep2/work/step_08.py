code = open('solve.py').read()
code = code.replace("Bbus, Bf, Pbusinj, Pfinj = makeBdc", "Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc")
open('solve.py','w').write(code)
exec(code)