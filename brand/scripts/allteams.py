s=open('/home/claude/brand/top10.py').read()
a=s.index("R=data.read_csv(data.D/'rankings.csv')");exec(s[:a].split("im,d=page")[0]) if 0 else exec(s[:a])
import re,csv
back={c.name(t):t for t in m.r}
listed={r['team'] for r in data.read_csv(data.D/'teams_2027.csv')}
R=[r for r in data.read_csv(data.D/'rankings.csv') if back[r['team']] in listed];print(len(R),'ranked; missing',sorted(listed-{back[r['team']] for r in R}))
def full(t):
    t={'Northern Ky.':'Northern Kentucky','Md. Eastern Shore':'Maryland Eastern Shore',"American Int'l":'American International'}.get(t,t)
    return re.sub(r' St\.(?= |$)',' State',t)
n=14;h=(c.BOTTOM-c.TOP-6)/n;files=[];rows_=[]
for k in range(0,len(R),n):
    ch=R[k:k+n];im,d=page(f'Every team, ranked: {k+1} to {k+len(ch)}')
    for i,r in enumerate(ch):
        t=back[r['team']];y=c.TOP+3+h*(i+.5);rk=k+i+1
        if i:d.line((M,c.TOP+3+h*i,W-M,c.TOP+3+h*i),fill=c.LINE,width=2)
        d.text((M+58,y),str(rk),font=c.font(42,'Bold'),fill=G if rk==1 else c.MUTE,anchor='rm')
        c._logo(im,t,known,M+92,y,56)
        d.text((M+176,y),full(r['team']),font=c.font(42,'SemiBold'),fill=c.INK,anchor='lm')
        d.text((W-M-6,y),f"{int(r['rating']):,}",font=c.font(42,'Bold'),fill=c.SOFT,anchor='rm');rows_.append((rk,full(r['team']),r['rating']))
    if len(ch)<n:
        d.line((M,c.TOP+3+h*len(ch),W-M,c.TOP+3+h*len(ch)),fill=c.LINE,width=2)
        d.text((W/2,c.TOP+3+h*(len(ch)+n)/2),'Not enough games to rate yet: Pacific, Mercy, 3 Puerto Rico schools',font=c.fit(d,'Not enough games to rate yet: Pacific, Mercy, 3 Puerto Rico schools',36,W-2*M,'Medium'),fill=c.MUTE,anchor='mm')
    f=f'/home/claude/s/all_teams_{k//n+1}.jpg';im.save(f,quality=95,subsampling=0);files.append(f)
s_=Image.new('RGB',(1640,1360),'gray')
for i,f in enumerate(files):s_.paste(Image.open(f).resize((540,675)),(i%3*550,i//3*685))
s_.save('/tmp/sheet.png');print(rows_[:14],rows_[-3:])
