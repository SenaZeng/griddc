s = open('solve.py').read().replace("Bbus, Bf, Pbusinj, Pfinj = makeBdc(bus, br)", "Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, br)")
open('solve.py','w').write(s)
exec(s)