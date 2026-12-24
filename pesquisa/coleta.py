import json,re,os,html,urllib.request,concurrent.futures as cf
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AlexandriaFontes/1.0 (+https://alexandria.hubstry.dev)'}
def get(u,h={},t=25):
    with urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h}),timeout=t) as r: return r.read(6_000_000),r.geturl(),r.headers
items={x['nome']:x for f in('dev.json','geral.json') for x in json.load(open(f))}
tok={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'}
def clean(b):
    t=b.decode('utf8','replace');t=re.sub(r'(?is)<(script|style|svg).*?</\1>',' ',t);return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',t)))
def one(l):
    n,repo,npm,pypi,urls=l.rstrip('\n').split('|',4);x=items[n];o={'nome':n,'ano':x['ano_de_lançamento'],'pag':[]}
    if repo:
        try:
            b,_,_=get('https://api.github.com/repos/'+repo,tok);r=json.loads(b)
            o['gh']={'repo':r['full_name'],'criado':r['created_at'][:10],'lic':(r.get('license')or{}).get('spdx_id'),'arq':r['archived'],'push':r['pushed_at'][:10]}
            b,_,h=get(f"https://api.github.com/repos/{r['full_name']}/commits?per_page=1",tok);m=re.search(r'[?&]page=(\d+)>; rel="last"',h.get('Link')or'')
            if m:
                b,_,_=get(f"https://api.github.com/repos/{r['full_name']}/commits?per_page=1&page={m[1]}",tok);c=json.loads(b)[0]['commit']['author'];o['gh']['c1']=c['date'][:10]+' '+c['name']
            b,_,h=get(f"https://api.github.com/repos/{r['full_name']}/releases?per_page=100",tok);m=re.search(r'[?&]page=(\d+)>; rel="last"',h.get('Link')or'')
            if m:b,_,_=get(f"https://api.github.com/repos/{r['full_name']}/releases?per_page=100&page={m[1]}",tok)
            q=json.loads(b)
            if q:o['gh']['r1']=q[-1]['tag_name']+' '+(q[-1]['published_at']or'')[:10]
        except Exception as e:o['gherr']=repr(e)[:90]
    if npm:
        try:
            r=json.loads(get('https://registry.npmjs.org/'+npm.replace('/','%2f'))[0]);t=r['time'];v=sorted((d,k)for k,d in t.items()if k not in('created','modified'))
            o['npm']={'1a':v[0][1]+' '+v[0][0][:10],'1.0':t.get('1.0.0','')[:10],'lic':str(r.get('license')),'autor':str((r.get('author')or{}).get('name'))}
        except Exception as e:o['npmerr']=repr(e)[:90]
    if pypi:
        try:
            r=json.loads(get(f'https://pypi.org/pypi/{pypi}/json')[0]);v=sorted((f[0]['upload_time'][:10],k)for k,f in r['releases'].items()if f);o['pypi']={'1a':' '.join(v[0]),'lic':str(r['info'].get('license_expression')or r['info'].get('license'))[:30]}
        except Exception as e:o['pypierr']=repr(e)[:90]
    sobren=[w for w in re.findall(r"[A-ZÀ-Þ][\w'-]{3,}",x['autor'].split(' (')[0])][-6:]
    for u in urls.split():
        p={'u':u}
        try:
            b,f,_=get(u)
            if b[:4]==b'%PDF':
                import subprocess;t=re.sub(r'\s+',' ',subprocess.run(['pdftotext','-l','8','-','-'],input=b,capture_output=True).stdout.decode('utf8','replace'))
            else:t=clean(b)
            if f!=u:p['f']=f
            ex=[]
            for m in re.finditer(str(o['ano']),t):
                if len(ex)<6 and(not ex or m.start()-ex[-1][0]>150):ex.append((m.start(),t[max(0,m.start()-110):m.end()+90]))
            p['ano']=[e[1]for e in ex];p['aut']=[s for s in dict.fromkeys(sobren)if s in t];p['n']=len(t)
            if not ex:
                m=re.search(r'\b(founded|announced|designed|developed|first|began|created|started|released|introduced|launched|history|originally)\b[^.]{0,80}\b(19|20)\d\d',t)
                p['alt']=t[max(0,m.start()-60):m.end()+60] if m else t[:120]
        except Exception as e:p['err']=repr(e)[:80]
        o['pag'].append(p)
    return o
ls=[l for l in open('cand.txt')if l.strip()]
with cf.ThreadPoolExecutor(12)as ex:R=list(ex.map(one,ls))
json.dump(R,open('evidencias.json','w'),ensure_ascii=False,indent=1)
print(len(R))
