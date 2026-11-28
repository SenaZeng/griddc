import json
phi = 0.056676112907733944
with open('answer.json','w') as f:
    json.dump({'value': phi}, f)
print(open('answer.json').read())
