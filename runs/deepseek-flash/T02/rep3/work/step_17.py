s = open('solve.py').read()
s = s.replace("""json.dump({'value': float(round(x[-1], 5)),
           'dispatch': {g: float(round(v, 6)) for g, v in zip(gens.gen_id, x[:ng])}},
          open('answer.json', 'w'), indent=1)""",
"""# 最优解中 line_9 恰好达到限额，留 1e-5 MW 裕度，避免浮点误差越限
dc = round(x[-1], 5) - 1e-5
disp = {g: float(round(v, 8)) for g, v in zip(gens.gen_id, x[:ng])}
disp['gen_2'] = float(round(tot + dc - (sum(disp.values()) - disp['gen_2']), 8))
assert abs(sum(disp.values()) - (tot + dc)) < 1e-6
json.dump({'value': float(round(dc, 5)), 'dispatch': disp}, open('answer.json', 'w'), indent=1)
print('value', dc, 'gen_2', disp['gen_2'])""")
open('solve.py','w').write(s)
print(s[-700:])