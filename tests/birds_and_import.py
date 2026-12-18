import pathlib
import asyncio,json,time,zipfile,io,random
from playwright.async_api import async_playwright
U=(pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri(); D=86400000; now=int(time.time()*1000)
C=['black','white','grey','brown','green','blue','orange','yellow'];W=['garden','bush','open','water','air'];DO=['ground','flit','flower','perch','swim','fly']
T={'Pīwakawaka':(0,['brown','orange'],'garden','flit'),'Tūī':(1,['black','white'],'garden','flower'),'Kererū':(2,['green','white'],'bush','perch'),'Pūkeko':(3,['blue','orange'],'open','ground'),'Ruru':(1,['brown','yellow'],'bush','perch'),
'Tauhou':(0,['green','white'],'garden','flit'),'Riroriro':(0,['grey','white'],'bush','flit'),'Korimako':(0,['green','brown'],'bush','flower'),'Kōtare':(1,['blue','yellow'],'water','perch'),'Warou':(0,['blue','orange'],'air','fly'),'Tarāpunga':(2,['white','grey'],'water','ground'),'Karoro':(3,['white','black'],'water','ground'),'Mallard':(3,['green','brown'],'water','swim'),
'House sparrow':(0,['brown','grey'],'garden','ground'),'Blackbird':(1,['black','yellow'],'garden','ground'),'Song thrush':(1,['brown','white'],'garden','ground'),'Starling':(1,['black','green'],'open','ground'),'Myna':(1,['brown','yellow'],'open','ground'),'Magpie':(2,['black','white'],'open','ground'),'Goldfinch':(0,['yellow','orange'],'open','flit'),
'Kākāriki':(1,['green','orange'],'bush','flit'),'Kākā':(2,['brown','orange'],'bush','fly'),'Kea':(3,['green','orange'],'open','ground'),'Weka':(3,['brown'],'bush','ground'),'Toutouwai':(0,['grey','white'],'bush','ground'),'Miromiro':(0,['black','white'],'bush','flit'),'Tīeke':(1,['black','orange'],'bush','flit'),'Hihi':(0,['black','yellow'],'bush','flower'),'Kōkako':(2,['grey','blue'],'bush','perch'),'Tītitipounamu':(0,['green','white'],'bush','flit'),
'Takahē':(3,['blue','green'],'open','ground'),'Kiwi':(3,['brown'],'bush','ground'),'Kārearea':(2,['brown','white'],'air','fly'),'Kāhu':(3,['brown'],'air','fly'),'Kororā':(2,['blue','white'],'water','swim'),'Matuku moana':(3,['grey','white'],'water','ground'),'Tōrea':(3,['black','orange'],'water','ground'),'Pūtangitangi':(3,['orange','white'],'open','ground'),'Whio':(3,['blue','grey'],'water','swim'),'Poaka':(2,['white','black'],'water','ground')}
H='Submission ID,Common Name,Scientific Name,Taxonomic Order,Count,State/Province,County,Location ID,Location,Latitude,Longitude,Date,Time,Protocol,Observation Details,Checklist Comments'
def row(sci,date,cn='X',note=''): return f'S1,{cn},{sci},1,1,NZ-AUK,,L1,"Park, ""Big"" one",-36,174,{date},08:00 AM,Traveling,"{note}",'
csv1='\ufeff'+'\r\n'.join([H,row('Rhipidura fuliginosa placabilis','2019-03-02','New Zealand Fantail','line one\nline, two'),row('Rhipidura fuliginosa','2019-03-02'),row('Rhipidura fuliginosa','2020-05-05'),row('Porphyrio melanotus','2021-01-01'),row('Anas platyrhynchos (Domestic type)','2021-01-01'),row('Anas platyrhynchos x superciliosa','2022-01-01'),row('Larus sp.','2022-01-01'),row('Sula x','2022-01-01'),row('Apteryx owenii','2021-06-06'),row('Cyanoramphus auriceps','2021-06-06'),row('Zenaida nz','2022-02-02','Kea'),row('Petroica longipes','2022-02-02','<img src=x onerror=alert(1)>'),row('Passer domesticus','2022-02-30')])+'\r\n'
def z(name,txt):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as f: f.writestr(name,txt)
    return b.getvalue()
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome');errs=[]
    async def page(store=None,w=390,h=780):
        c=await b.new_context(viewport={'width':w,'height':h}); g=await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); await g.goto(U,wait_until='domcontentloaded')
        if store: await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps(store)); await g.reload(wait_until='domcontentloaded')
        return g
    g=await page()
    async def clues(a):
        await g.click('#saw')
        for k,v in zip('scwd',a):
            if v is None: await g.evaluate("document.getElementById('unsure').click()"); continue
            ids=[v] if k=='s' else [C.index(x) for x in v] if k=='c' else [(W if k=='w' else DO).index(v)]
            for i in ids: await g.evaluate(f"document.getElementById('o{i}').click()")
            if k=='c': await g.evaluate("document.getElementById('next').click()")
        r=await g.locator('.match .name').all_inner_texts(); await g.evaluate("document.getElementById('log').close()"); return r
    first=0;miss=[];ns=[0,0];wr=[0,0]
    for n,a in T.items():
        r=await clues(a); first+=r[:1]==[n]
        if r[:1]!=[n]: print('  ',n,r)
        if n not in r: miss.append((n,r))
        for i in range(4):
            q=list(a);q[i]=None;r=await clues(q);ns[1]+=1;ns[0]+=n in r
            opts=[(a[0]+1)%4 if a[0]<3 else 2] if i==0 else [[a[1][0],x] for x in ('grey','black') if x not in a[1]][:1] if i==1 else [x for x in W if x!=a[2]] if i==2 else [x for x in DO if x!=a[3]]
            for w in opts: q=list(a);q[i]=w;r=await clues(q);wr[1]+=1;wr[0]+=n in r
    print('right first',first,'of',len(T),' not in top three',miss,' one unsure',ns,' one wrong',wr)
    # import
    async def choose(g,name,data): await g.set_input_files('#file',{'name':name,'mimeType':'application/octet-stream','buffer':data}); await g.wait_for_timeout(250)
    async def openimp(g): await g.click('#bookb'); await g.click('#imp')
    inn=lambda g:g.inner_text('#bringin'); sd=lambda g:g.inner_text('#seeds')
    g=await page(); await openimp(g); await g.screenshot(path='i1.png')
    for nm,d in (('junk.zip',b'PK\x03\x04'+b'0'*50),('x.csv',b'a,b\n1,2'),('e.csv',b''),('n.zip',z('readme.txt','hi'))): await choose(g,nm,d); print('bad',nm,'->',await g.inner_text('#oops'))
    await choose(g,'ebird.zip',z('MyEBirdData.csv',csv1)); t=await inn(g); print('review:',t.replace('\n',' | ')); await g.screenshot(path='i2.png')
    await g.click('#doit'); await g.wait_for_timeout(500); print('seeds 100:',await sd(g),'|',await g.inner_text('#toast'))
    st=lambda g:g.evaluate("JSON.parse(localStorage.getItem('birdr.v1'))"); print('past',(await st(g))['past'])
    await g.wait_for_timeout(9000); print('visiting',await g.evaluate("[...document.querySelectorAll('.bird')].map(x=>x.getAttribute('aria-label').split(',')[0])"))
    await openimp(g); await choose(g,'again.csv',csv1.encode()); print('same file:',(await inn(g)).split('\n')[0],await g.locator('#doit').count())
    await g.click('#again'); today=time.strftime('%m-%d-%Y')
    csv2=csv1+'\r\n'.join([row('Rhipidura fuliginosa',today),row('Larus dominicanus',today),row('Rhipidura fuliginosa','2018-01-01'),row('Turdus merula','2018-01-01'),row('Turdus merula','2018-01-02')])
    await choose(g,'two.csv',csv2.encode()); await g.click('#doit'); print('second import 100+10 fantail+30 karoro+20 blackbird+0 old =160:',await sd(g)); await g.reload(wait_until='domcontentloaded'); print('reload',await sd(g))
    await openimp(g); await g.click('#unbring'); await g.click('#unbring'); await g.click('#shutbring'); print('removed:',await sd(g),(await st(g))['sightings'])
    # old save, then import keeps seeds
    g=await page({'sightings':[{'id':'fantail','at':now-3*D},{'id':'fantail','at':now-2*D},{'id':'ruru','at':now-2*D},{'id':'ruru','at':now-2*D+1000}],'items':[{'i':'flowers','x':200,'y':640,'on':True}]}); print('old save 40+10+80+2-30=102:',await sd(g))
    await openimp(g); await choose(g,'ebird.zip',z('a/MyEBirdData.csv',csv1)); await g.click('#doit'); print('after import 202:',await sd(g)); await g.click('#bookb'); await g.wait_for_timeout(400); await g.screenshot(path='i3.png')
    g=await page(None,360); print('360',await g.evaluate("[...document.querySelectorAll('#acts>*')].map(e=>{const r=e.getBoundingClientRect();return [e.id,Math.round(r.left),Math.round(r.right),Math.round(r.height)]})"))
    # all birds moving
    ids=await g.evaluate("0") ; s=open(pathlib.Path(__file__).resolve().parent.parent/'index.html').read(); import re
    ids=re.findall(r"^  id:'(\w+)'",s,re.M); print(len(ids),'birds')
    g=await page({'sightings':[{'id':i,'at':now-D*k} for k in (2,1) for i in ids]},1280,760)
    await g.wait_for_timeout(45000); await g.screenshot(path='w1.png'); print('fps',await g.evaluate("new Promise(r=>{let n=0,t=performance.now();const f=()=>{n++;performance.now()-t<3000?requestAnimationFrame(f):r(Math.round(n/3))};f()})"),await g.locator('.bird').count())
    await g.click('#bookb'); await g.set_viewport_size({'width':480,'height':2600}); await g.wait_for_timeout(400); await g.screenshot(path='book.png')
    print('errors',errs); await b.close()
asyncio.run(main())
