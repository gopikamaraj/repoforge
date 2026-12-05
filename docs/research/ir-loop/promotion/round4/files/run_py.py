import json,sys
from semantics import evaluate
names=['value', 'rules']
for row in json.load(open(sys.argv[1],encoding='utf-8')):
    try: print(json.dumps(evaluate(dict(zip(names,row)))))
    except Exception as e: print(json.dumps('<raised '+type(e).__name__+'>'))
