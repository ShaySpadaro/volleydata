import sys,json;sys.path.insert(0,'/home/claude/volleydata')
from picks import cards as c, colors, logos, data, model, players
from PIL import Image,ImageDraw
W,H,M=c.W,c.H,c.M;G='#00FF66'
sh,_=players.shares();L={}
for r in data.read_csv(data.D/'boxes.csv'):L.setdefault(r['gid'],{}).setdefault(r['team'],set()).add(players.key(r['player']))
m=model.build(data.all_results(),'2027-01-05',sh,players.rosters(),L);m.start_season(2027)
p=m.predict('Penn St.','Ball St.');print('PSU',p)
known,pal=logos.slugs(),colors.table()
def page(sub):
    im=Image.open(c.ROOT/'brand/background.png').convert('RGB');d=ImageDraw.Draw(im)
    k=Image.open(c.ROOT/'brand/volleydata_post.png').convert('RGBA');k=k.resize((600,round(k.height*600/k.width)),Image.LANCZOS)
    im.paste(k,((W-600)//2,round(112-k.height/2)),k)
    d.text((W/2,184),sub,font=c.font(44,'SemiBold'),fill=c.INK,anchor='mm')
    line(d,c.TOP);line(d,c.BOTTOM);d.text((W/2,1274),'@volleydata',font=c.font(36,'SemiBold'),fill=c.MUTE,anchor='mm')
    return im,d
def line(d,y):d.line((M,y,W-M,y),fill=c.LINE,width=3)
def rows(d,y,texts,size,w,col,gap):
    for i,t in enumerate(texts):d.text((W/2,y+i*gap),t,font=c.fit(d,t,size,W-2*M,w),fill=col,anchor='mm')
S="Men's college volleyball, by the numbers"

# hook

R=data.read_csv(data.D/'rankings.csv')[:10];back={c.name(t):t for t in m.r}
print('jan version',[t for t in sorted((t for t in m.r if t in m.known),key=lambda t:-m.r[t])[:12]])
im,d=page("The algorithm's preseason top 10")
FULL={'Long Beach St.':'Long Beach State','Ball St.':'Ball State','Penn St.':'Penn State','Ohio St.':'Ohio State'}
h=(c.BOTTOM-c.TOP)/10
for i,r in enumerate(R):
    t=back[r['team']];y=c.TOP+h*(i+.5)
    if i:d.line((M,c.TOP+h*i,W-M,c.TOP+h*i),fill=c.LINE,width=2)
    d.text((M+70,y),str(i+1),font=c.font(58,'ExtraBold'),fill=G if i==0 else c.MUTE,anchor='rm')
    c._logo(im,t,known,M+116,y,78)
    d.text((M+230,y),FULL.get(r['team'],r['team']),font=c.font(54,'Bold'),fill=c.INK,anchor='lm')
im.save('/home/claude/s/preseason_top10.jpg',quality=95,subsampling=0)
