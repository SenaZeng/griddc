code = open('solve2.py').read().replace("EPS = 1e-4","EPS = 1e-6")
# remove bus 6 equality constraint lines
code = code.replace("""r = np.zeros(nvar); r[:nu] = M[6, :]
Aeq.append(r); beq.append(base_load[6])""","")
code = code.replace("open('answer.json','w')","open('answer_final.json','w')")
open('solve3.py','w').write(code)
exec(compile(code,'solve3.py','exec'))
