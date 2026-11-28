import os, json
for fn in ['network.json','generators.csv','limits.csv','load_profile.csv','task.json']:
    print('---', fn)
    if fn.endswith('.json'):
        with open(fn) as f:
            data=json.load(f)
        if fn=='network.json':
            print('keys', data.keys())
            for k in data:
                print(k, type(data[k]), (len(data[k]) if hasattr(data[k],'__len__') else ''))
        else:
            print(json.dumps(data, indent=2)[:2000])
    else:
        with open(fn) as f:
            print(f.read()[:2000])
