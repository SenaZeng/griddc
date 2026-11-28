import json
ans={"value": 103.09577864583304, "rigid_value": 77.77687499999975}
with open('answer.json','w') as f:
    json.dump(ans,f)
print(open('answer.json').read())