import os
import threading,time,random,ipaddress
from concurrent.futures import ThreadPoolExecutor
import requests
from flask import Flask,jsonify,send_from_directory
app=Flask(__name__)
lock=threading.Lock(); state={'rows':[],'status':'Đang tải','checked':0,'total':0,'updated':''}
BASE='https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/'
def check(item):
 p,addr=item; scheme={'socks4':'socks4a','socks5':'socks5h','https':'http'}.get(p,p)
 start=time.monotonic()
 try:
  with requests.Session() as s:
   s.trust_env=False
   r=s.get('https://ipinfo.io/json',proxies={'https':scheme+'://'+addr,'http':scheme+'://'+addr},timeout=(3,5)); r.raise_for_status(); d=r.json(); ipaddress.ip_address(d['ip'])
   return {'type':p,'addr':addr,'country':(d.get('country') if isinstance(d.get('country'),str) and len(d['country'])==2 and d['country'].isalpha() else '?'),'ms':round((time.monotonic()-start)*1000)}
 except Exception:return None
def worker():
 while True:
  start=time.monotonic(); items=[]; errors=0
  for p in ('http','socks4','socks5'):
   try:
    r=requests.get(BASE+p+'.txt',timeout=15);r.raise_for_status()
    for a in set(r.text.splitlines()):
     try:
      host,port=a.strip().rsplit(':',1)
      if ipaddress.ip_address(host).is_global and 0<int(port)<65536:items.append((p,a.strip()))
     except ValueError:pass
   except requests.RequestException:errors+=1
  preferred=[]
  for protocol in ('http','socks4','socks5'):
   for url in [f'https://api.proxyscrape.com/v2/?request=getproxies&protocol={protocol}&timeout=10000&country=VN', f'https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/countries/VN/data.txt']:
    try:
     r=requests.get(url,timeout=15);r.raise_for_status()
     for line in r.text.splitlines():
      line=line.strip(); p,addr=(line.split('://',1) if '://' in line else (protocol,line))
      if p not in ('http','https','socks4','socks5'):continue
      try:
       host,port=addr.rsplit(':',1)
       if ipaddress.ip_address(host).is_global and 0<int(port)<65536:preferred.append((p,addr))
      except ValueError:pass
    except requests.RequestException:errors+=1
  preferred=list(dict.fromkeys(preferred));random.shuffle(preferred)
  random.shuffle(items);items=list(dict.fromkeys(preferred[:160]+items))[:240]
  items=list(dict.fromkeys(items+[('https',a) for p,a in items if p=='http']))
  with lock:state.update(status='Đang kiểm tra',checked=0,total=len(items))
  rows=[]
  with ThreadPoolExecutor(max_workers=24) as pool:
   from concurrent.futures import as_completed
   for f in as_completed([pool.submit(check,i) for i in items]):
    row=f.result()
    if row:rows.append(row)
    with lock:state['checked']+=1
  with lock:state.update(rows=sorted(rows,key=lambda r:(r['country']!='VN',r['ms'])),status='Hoàn tất' if not errors else 'Một số nguồn không tải được',updated=time.strftime('%H:%M:%S'))
  time.sleep(max(0,60-(time.monotonic()-start)))
@app.route('/')
def index():return send_from_directory(app.root_path,'index.html')
@app.route('/api')
def api():
 with lock:return jsonify(state)
if __name__=='__main__':
 threading.Thread(target=worker,daemon=True).start();app.run(host='0.0.0.0',port=int(os.environ.get('PORT','8765')),debug=False)
