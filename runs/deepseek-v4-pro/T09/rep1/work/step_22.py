import json
P = 374.0071170111296
rigid = 372.295576236383
ans = {"value": P, "rigid_value": rigid}
with open('answer.json','w') as f:
    json.dump(ans, f)
print(open('answer.json').read())
