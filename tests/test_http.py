import json,time
from urllib.request import Request,urlopen
BASE='http://127.0.0.1:8765'
def call(path='/state',body=None):
 data=json.dumps(body).encode() if body is not None else None
 r=urlopen(Request(BASE+path,data=data,headers={'Content-Type':'application/json'}),timeout=10)
 return json.load(r)
call('/command',{'action':'restart'})
call('/command',{'action':'auto'})
time.sleep(.2);s=call();assert s['mode']=='AUTO'
call('/command',{'action':'stop'});time.sleep(.2);s=call();assert s['mode']=='SAFE' and s['left']==s['right']==0
call('/command',{'action':'auto'});time.sleep(.2);assert call()['mode']=='SAFE'
call('/command',{'action':'reset'});time.sleep(.2);assert call()['mode']=='MANUAL'
assert 'AQUABOT AI' in urlopen(BASE).read().decode()
print('HTTP API: AUTO, ESTOP, lock, reset, HTML delivery PASS')
