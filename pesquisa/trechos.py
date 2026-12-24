import re,html,urllib.request,subprocess,os,concurrent.futures as cf
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AlexandriaFontes/1.0 (+https://alexandria.hubstry.dev)'}
C={}
def tx(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30) as r:b=r.read(12000000);f=r.geturl()
        t=subprocess.run(['pdftotext','-','-'],input=b,capture_output=True).stdout.decode('utf8','replace') if b[:4]==b'%PDF' else html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?is)<(script|style).*?</\1>',' ',b.decode('utf8','replace'))))
        return re.sub(r'\s+',' ',t),f
    except Exception as e:return None,repr(e)[:50]
L=[l.rstrip('\n') for l in open('pesquisa/autores.txt') if l.strip()]
P=[]
for l in L:
    i=l.index('|');j=l.rindex('|');P.append((l[:i],l[i+1:j],l[j+1:].split()))
us=list(dict.fromkeys(u for p in P for u in p[2]))
with cf.ThreadPoolExecutor(8) as ex:R=dict(zip(us,ex.map(tx,us)))
for n,k,U in P:
    print('@@#',n)
    for u in U:
        t,f=R[u]
        if t is None:print('@@  X',u[:110],f);continue
        if n.startswith('#ANO'):
            print('@@  -',u[:120],len(t));last=-999;c=0
            for m in re.finditer(k,t):
                if m.start()-last<200:continue
                last=m.start();c+=1;print('@@     >',t[max(0,m.start()-130):m.end()+110])
                if c>=4:break
        else:
            ks=[x for x in re.split(r'[;|]',k)];a=[x for x in ks if re.search(x,t)];fa=[x for x in ks if x not in a]
            print('@@  -',u[:120],'TEM',a,'FALTA',fa)
            if a:
                best=None
                for m in re.finditer(a[0],t):
                    w=t[max(0,m.start()-120):m.end()+120]
                    if re.search(r'(?i)creat|design|invent|develop|author|wrote|written|origin|founder|father|led by|by ',w):best=w;break
                print('@@     >',best or '(sem contexto de autoria)')
