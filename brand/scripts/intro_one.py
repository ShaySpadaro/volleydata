import sys,json;sys.path.insert(0,'/home/claude/volleydata')
from picks import cards as c, colors, logos, data, model, players
from PIL import Image,ImageDraw
W,H,M=c.W,c.H,c.M;G='#00FF66'
sh,_=players.shares();m=model.build(data.all_results(),'2027-01-05',sh,players.rosters());m.start_season(2027)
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
im,d=page(S)
x=M+36;y=386
def para(lines,size,w,col,gap,after):
    global y
    for t in lines:
        assert d.textlength(t,font=c.font(size,w))<W-2*x,t
        d.text((x,y),t,font=c.font(size,w),fill=col,anchor='lm');y+=gap
    y+=after
para(["Hey, I built an algorithm","that predicts who wins","every college men's","volleyball game."],74,'Bold',c.INK,84,44)
para(["Every day I'll post the D1 and D2 games and","what % chance each team has to win. Then the","next day you can see how it did."],44,'Medium',c.SOFT,58,34)
para(["I'll also throw in other stats I think are cool."],44,'Medium',c.SOFT,58,34)
para(["It's going to get some wrong. Let's see how many."],44,'Bold',G,58,0)
print('ends',y)
im.save('/home/claude/s/volleydata_intro.jpg',quality=95,subsampling=0)
