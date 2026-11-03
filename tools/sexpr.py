import re
TOK=re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)')
def parse(s):
    stack=[[]]
    for m in TOK.finditer(s):
        t=m.group(1)
        if t=='(':stack.append([])
        elif t==')':
            x=stack.pop();stack[-1].append(x)
        else: stack[-1].append(Q(t[1:-1].replace('\\"','"')) if t[0]=='"' else t)
    return stack[0][0] if len(stack[0])==1 else stack[0]
class Q(str): pass
def dump(x,ind=0):
    if not isinstance(x,list):
        return '"'+x.replace('"','\\"')+'"' if isinstance(x,Q) else str(x)
    if all(not isinstance(i,list) for i in x):
        return '('+' '.join(dump(i) for i in x)+')'
    pad='\n'+'\t'*(ind+1)
    return '('+''.join((pad if isinstance(i,list) else (' ' if k else ''))+dump(i,ind+1) for k,i in enumerate(x))+'\n'+'\t'*ind+')'
def find(x,key): return [i for i in x if isinstance(i,list) and i and i[0]==key]
def one(x,key):
    r=find(x,key); return r[0] if r else None
