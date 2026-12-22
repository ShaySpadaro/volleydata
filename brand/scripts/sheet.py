import sys,json,re,os;sys.path.insert(0,'/home/claude/volleydata')
from collections import defaultdict
from picks import cards as c,logos,data
from PIL import Image,ImageDraw
D=data.D;W=c.W;G='#00FF66';known=logos.slugs()
NM={'Northern Ky.':'Northern Kentucky','UMES':'Md. Eastern Shore',"American Int'l":"American Int'l"}
def full(t):return re.sub(r' St\.(?= |$)',' State',NM.get(t,c.name(t)))
div={r['team']:r['division'] for r in data.read_csv(D/'teams_2027.csv')};back={c.name(t):t for t in div}
rank=[(back[r['team']],int(r['rating'])) for r in data.read_csv(D/'rankings.csv')]
tot=defaultdict(lambda:defaultdict(int))
for r in data.read_csv(D/'team_box.csv'):
    if r['date'][:4]=='2026':
        for k,v in r.items():
            if k not in('date','gid','team'):tot[r['team']][k]+=int(v)
        tot[r['team']]['n']+=1
rec=json.load(open('/tmp/records.json')) if os.path.exists('/tmp/records.json') else {}
def stats(t):
    x=tot.get(t)
    if not x or not x['sets']:return {}
    s=x['sets'];return dict(hit=(x['kills']-x['errors'])/x['attacks'],k=x['kills']/s,a=x['aces']/s,b=(x['solos']+x['block_assists']/2)/s,dg=x['digs']/s)
ST={t:stats(t) for t,_ in rank}
OFF=json.load(open(D/'team_stats.json'))['stats'];LATE={'Hawaii','UC Irvine','Long Beach St.','Ball St.'}      # these four played after the NCAA's last update
for title,key,col in(('Hitting Percentage','hit','Pct.'),('Kills Per Set','k','Per Set'),('Aces Per Set','a','Per Set'),('Blocks Per Set','b','Per Set'),('Digs Per Set','dg','Per Set')):
    for r in OFF[title]['rows']:
        if r['Team'] in ST and r['Team'] not in LATE:ST[r['Team']][key]=float(r[col])
def wp(t):
    if t not in rec:return None
    w,l=map(int,rec[t].split('-'));return w/(w+l)
COL=[('PTS',lambda t,p:p,lambda v:f'{v:,}'),('W-L',lambda t,p:wp(t),None),('HIT %',lambda t,p:ST[t].get('hit'),lambda v:f'{v:.3f}'.replace('0.','.')),
     ('KILLS',lambda t,p:ST[t].get('k'),lambda v:f'{v:.1f}'),('ACES',lambda t,p:ST[t].get('a'),lambda v:f'{v:.2f}'),('BLOCKS',lambda t,p:ST[t].get('b'),lambda v:f'{v:.2f}'),('DIGS',lambda t,p:ST[t].get('dg'),lambda v:f'{v:.1f}')]
vals=[[f(t,p) for t,p in rank] for _,f,_ in COL]
def shade(j,v):
    if v is None:return None
    s=sorted(x for x in vals[j] if x is not None);q=sum(x<v for x in s)/max(1,len(s)-1)   # share of teams below
    return q
def mix(q):
    a=(10,15,13);b=(11,122,62);k=max(0,(q-.35)/.65)**1.4;return tuple(round(a[i]+(b[i]-a[i])*k) for i in range(3))
GRID='#26352E';HEAD='#15211B';X0,X1=62,W-62
xs=[X0,X0+58,X0+58+270];w=(X1-xs[2])/len(COL);xs+=[xs[2]+w*(i+1) for i in range(len(COL))]
N=14;pages=[rank[i:i+N] for i in range(0,len(rank),N)];files=[]
for pi,ch in enumerate(pages):
    im=Image.open(c.ROOT/'brand/background.png').convert('RGB');d=ImageDraw.Draw(im)
    k=Image.open(c.ROOT/'brand/volleydata_post.png').convert('RGBA');k=k.resize((520,round(k.height*520/k.width)),Image.LANCZOS)
    im.paste(k,((W-520)//2,round(100-k.height/2)),k)
    y=154                                                             # formula bar
    d.rectangle((X0,y,X1,y+48),fill=HEAD,outline=GRID,width=2);d.line((X0+58,y,X0+58,y+48),fill=GRID,width=2);d.line((X0+118,y,X0+118,y+48),fill=GRID,width=2)
    d.text((X0+29,y+24),f'B{pi*N+1}',font=c.font(28,'SemiBold'),fill=c.SOFT,anchor='mm');d.text((X0+88,y+24),'fx',font=c.font(30,'Bold'),fill=G,anchor='mm')
    d.text((X0+136,y+24),'=PRESEASON_RANK(every D1 and D2 team, 2027)',font=c.font(31,'Medium'),fill=c.INK,anchor='lm')
    y+=58;d.rectangle((X0,y,X1,y+34),fill=HEAD)
    for i in range(1,len(xs)-1):d.text(((xs[i]+xs[i+1])/2,y+17),'ABCDEFGHI'[i-1],font=c.font(24,'Medium'),fill=G if i==2 else c.FAINT,anchor='mm')
    top=y;y+=34;d.rectangle((X0,y,X1,y+48),fill='#0E3B23')
    d.text((xs[1]+14,y+24),'TEAM',font=c.font(30,'Bold'),fill=c.INK,anchor='lm')
    for j,(h,_,_) in enumerate(COL):d.text(((xs[j+2]+xs[j+3])/2,y+24),h,font=c.font(29,'Bold'),fill=c.INK,anchor='mm')
    y+=48;y0=y;bot=1206;rh=(bot-y0)/N
    for i in range(N):
        yy=y0+i*rh;d.rectangle((xs[0],yy,xs[1],yy+rh),fill=HEAD)
        if i>=len(ch):continue
        t,p=ch[i];rk=pi*N+i+1;m=yy+rh/2
        d.text((xs[0]+29,m),str(rk),font=c.font(30,'Bold'),fill=G if rk==1 else c.SOFT,anchor='mm')
        for j,(h,f,fmt) in enumerate(COL):
            v=f(t,p);a,b=xs[j+2],xs[j+3];q=shade(j,v)
            if q is not None:d.rectangle((a,yy,b,yy+rh),fill=mix(q))
            s='-' if v is None else rec[t] if h=='W-L' else fmt(v)
            d.text(((a+b)/2,m),s,font=c.font(33,'Bold' if j==0 else 'SemiBold'),fill=c.INK if v is not None else c.FAINT,anchor='mm')
        c._logo(im,t,known,xs[1]+10,m,42);d.text((xs[1]+62,m),full(t),font=c.fit(d,full(t),34,xs[2]-xs[1]-70,'SemiBold'),fill=c.INK,anchor='lm')
    for i in range(N+1):d.line((X0,y0+i*rh,X1,y0+i*rh),fill=GRID,width=2)
    for x in xs:d.line((x,top,x,bot),fill=GRID,width=2)
    d.line((X0,top,X1,top),fill=GRID,width=2)
    if True:
        d.rectangle((xs[2],y0,xs[3],y0+rh),outline=G,width=5);d.rectangle((xs[3]-7,y0+rh-7,xs[3]+5,y0+rh+5),fill=G)
    if len(ch)<N:
        e=y0+len(ch)*rh;d.rectangle((xs[1]+2,e+2,X1-2,bot-2),fill='#0A0F0D');d.text(((xs[1]+X1)/2,(e+bot)/2),'Not rated yet: Pacific, Mercy, 3 Puerto Rico schools',font=c.font(32,'Medium'),fill=c.MUTE,anchor='mm')
    tx=X0                                                             # sheet tabs
    for q in range(len(pages)):
        a=q*N+1;lab=f'{a}-{a+len(pages[q])-1}';tw=112;on=q==pi
        d.rectangle((tx,1214,tx+tw,1256),fill='#0E3B23' if on else HEAD,outline=GRID,width=2)
        if on:d.rectangle((tx,1251,tx+tw,1256),fill=G)
        d.text((tx+tw/2,1234),lab,font=c.font(27,'Bold' if on else 'Medium'),fill=c.INK if on else c.FAINT,anchor='mm');tx+=tw+6
    d.text((X1,1235),'2026 stats, per set',font=c.font(27,'Medium'),fill=c.MUTE,anchor='rm')
    d.text((W/2,1281),'@volleydata',font=c.font(30,'SemiBold'),fill=c.MUTE,anchor='mm')
    f=f'/home/claude/s/sheet_{pi+1}.jpg';im.save(f,quality=95,subsampling=0);files.append(f)
print([t for t,_ in rank if not ST[t] or t not in rec]);s=Image.new('RGB',(1640,2040),'gray')
for i,f in enumerate((files[0],files[1],files[2],files[-1])):s.paste(Image.open(f).resize((810,1012)),(i%2*830,i//2*1026))
s.save('/tmp/sheet.png');print(len(rank),len(files))
