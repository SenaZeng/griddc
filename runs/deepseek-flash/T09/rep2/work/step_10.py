exec(open('step_09.py').read().split("res=linprog")[0])
res=linprog(c,A_ub=Asp,b_ub=b,A_eq=Asp[eqi],b_eq=b[eqi],bounds=[(0,None)]*nv,method='highs')
print(res.status,res.message,res.fun)
print('shape',Asp.shape, 'eqi',eqi, Asp[eqi].toarray()[0][:5])
