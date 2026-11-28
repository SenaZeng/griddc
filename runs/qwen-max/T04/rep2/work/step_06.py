code = open('solve.py').read()
code = code.replace("makeBdc(ppc['baseMVA'], ppc['bus'], ppc['branch'])", "makeBdc(ppc['bus'], ppc['branch'])")
# remove leftover dummy loop block
start = code.index("skipped = []")
end = code.index("# use MultiGraph")
code = code[:start] + "skipped = []\n\n" + code[end:]
open('solve.py','w').write(code)
exec(code)