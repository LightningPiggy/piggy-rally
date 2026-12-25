"""Original 360-pixel repeating panoramas and road furniture for Piggy Rally."""
from math import sin, pi
from random import Random

from PIL import Image, ImageDraw

WHITE = "#fffdea"
INK = "#180f31"

# Sky, horizon, distant peaks, sunlit rock, shaded face, ground and road.
MOON = [
    ("#080923","#121337","#242156","#533a86","#ae68bd","#7065a1","#b5aada","#454278","#9895b9","#575776",
     "#ececfb","#a9b5d3","#797fa6","#515583","#37395f","#222344"),
    ("#181034","#311547","#602666","#a6377d","#ff976e","#854774","#ffb290","#502755","#b56988","#794371",
     "#ffe0c4","#d692ae","#a66e98","#704979","#412f57","#261d41"),
    ("#03071e","#07132c","#0b2346","#104269","#35a0ad","#335789","#76cfea","#202e60","#4d76a1","#253f6b",
     "#c2faff","#74bedc","#467ba7","#375282","#202f60","#101b3d"),
]
CHRISTMAS = [
    ("#12144b","#212565","#35418b","#726cbc","#ffacc9","#696dad","#ffe8ff","#343a79","#868edf","#414e9b",
     "#fffdfc","#b4edff","#7bbee5","#4f83c9","#414f96","#272959"),
    ("#391961","#793d87","#d55a89","#ff9276","#ffdd90","#ab6c97","#fff0d3","#773c70","#ed9d9f","#93587b",
     "#fffaf0","#ffdfc8","#f0b4b1","#bf7996","#844977","#492851"),
    ("#031532","#052b4d","#05536b","#217c8b","#8cf5cb","#137189","#b2fff1","#143864","#59c6ce","#19738b",
     "#efffff","#9aeae8","#59c9d6","#2089b4","#195982","#103058"),
]


def star(d, x, y, colour, radius=2):
    d.line((x-radius, y, x+radius, y), fill=colour)
    d.line((x, y-radius, x, y+radius), fill=colour)


def earth(im, x, y):
    # A thin luminous limb, separate sea depths, clouds and a night side.
    d = ImageDraw.Draw(im)
    for r, c in ((26,"#27499e"),(24,"#5bdcff"),(23,"#edffff"),(22,"#2682df")):
        d.ellipse((x-r,y-r,x+r,y+r), c)
    d.ellipse((x-21,y-20,x+18,y+20), "#30beef")
    for pts in (
        [(-19,-8),(-11,-17),(-5,-16),(-1,-13),(4,-12),(0,-7),(-5,-5),(-8,1),(-7,6),(-14,0)],
        [(-7,3),(-1,4),(1,7),(8,9),(3,14),(-1,19),(-4,15),(-4,10)],
        [(8,-14),(13,-14),(18,-7),(18,1),(14,7),(10,5),(12,-1),(7,-4),(4,-8)],
    ):
        for dy,c in ((2,"#067d95"),(0,"#78eb76")):
            d.polygon([(x+a,y+b+dy) for a,b in pts], c)
    for j in range(-22,23):
        right = int((22*22-j*j)**0.5)
        edge = int(right*.72-j*.4)
        if edge < right:
            d.line((x+edge,y+j,x+right,y+j), "#2248a2")
    for dx,dy,length in ((-13,-15,11),(-18,-5,9),(-14,-4,12),(1,-9,10),
                         (3,-10,5),(-3,1,16),(-9,2,7),(-13,10,9),(-3,17,9)):
        d.line((x+dx,y+dy,x+dx+length,y+dy), WHITE)


def fir(d, x, ground, h, dark, light, snow=None):
    d.rectangle((x-1,ground-h//3,x+1,ground),dark)
    for row in range(3):
        y = ground-h+row*h//4
        r = (5+row*2)*h//32
        y2 = y+h*3//8
        d.polygon([(x,y),(x-r,y2),(x+r,y2)],dark)
        d.polygon([(x,y),(x-r,y2),(x-1,y2-2)],light)
        if snow:
            d.line((x-r,y2-1,x-1,y2-4,x+r,y2-1),snow,width=max(1,h//22))


def cabin(d, x, y, colour):
    d.rectangle((x-14,y-19,x+14,y),INK)
    d.rectangle((x-12,y-17,x+11,y-1),colour)
    d.rectangle((x+6,y-29,x+9,y-19),INK)
    for dx in (-9,4):
        d.rectangle((x+dx-1,y-12,x+dx+6,y-3),INK)
        d.rectangle((x+dx,y-11,x+dx+5,y-5),"#ffac43")
        d.line((x+dx,y-8,x+dx+5,y-8),WHITE)
        d.line((x+dx+2,y-11,x+dx+2,y-5),INK)
    d.polygon([(x-18,y-16),(x,y-31),(x+18,y-16)],INK)
    d.line((x-18,y-17,x,y-31,x+18,y-17),WHITE,width=4)
    d.rectangle((x-1,y-24,x+1,y-21),"#ffd865")
    for j in range(9):
        d.point((x-12+j*3,y-15),("#ff547d","#ffea56","#4ffada")[j%3])


def sky(p, winter):
    rng = Random(335)
    im = Image.new("RGB",(360,232),p[0])
    d = ImageDraw.Draw(im)
    for j, y in enumerate((41,67,92,115)):
        d.rectangle((0,y,359,231),p[j+1])
        for x in range(0,360,4):
            d.line((x,y+1,x+1,y+1),p[j])
            d.line((x+2,y-2,x+3,y-2),p[j+1])
    if not winter:
        for i in range(680):
            x = rng.randrange(360)
            y = int(50+22*sin(x*pi/180)+rng.gauss(0,6))
            d.point((x,y),rng.choice((p[2],p[3],p[1])))
    for i in range(125):
        x,y = rng.randrange(1,359),rng.randrange(4,108)
        if i%16 == 0:
            star(d,x,y,WHITE,1+i%3)
        else:
            d.point((x,y),rng.choice((p[6],WHITE,p[8])))
    if winter:
        for r,c in ((21,p[3]),(18,"#ffe5be"),(16,"#fff9d8")):
            d.ellipse((43-r,85-r,43+r,85+r),c)
        for dx,dy in ((-9,-5),(-6,-8),(5,7)):
            d.ellipse((43+dx,85+dy,46+dx,88+dy),"#ffe6c1")
    else:
        earth(im,43,85)
        d.line((275,57,299,45),p[6])
        d.line((274,57,285,52),WHITE,width=2)
        star(d,274,57,WHITE)
    # Jagged ridges with alternating faces and snow or sunlit caps.
    for i,(x,y,r) in enumerate(((24,107,49),(97,91,57),(171,103,54),
                                 (236,77,64),(293,103,53),(344,96,44))):
        y += (0 if winter else 9)
        for base in (x-360,x,x+360):
            d.polygon([(base-r,145),(base-12,y+12),(base-9,y+13),(base,y),
                       (base+9,y+9),(base+13,y+8),(base+r,145)],p[5])
            d.polygon([(base,y),(base+9,y+9),(base+13,y+8),(base+r,145),
                       (base+10,145),(base+3,y+22),(base-3,y+16)],p[7])
            d.polygon([(base-17,y+18),(base,y),(base+11,y+12),(base+4,y+9),
                       (base+1,y+13),(base-3,y+8),(base-7,y+15),(base-8,y+12)],p[6])
    for x in range(360):
        y = int(137+5*sin(x*pi/60)+3*sin(x*pi/36))
        d.line((x,y,x,231),p[8])
        d.point((x,y),p[6])
    if winter:
        for x in range(5,360,9):
            fir(d,x,145,rng.randint(10,31),p[7],p[9])
        for x in (13,109,204,296):
            fir(d,x,149,42,p[7],p[9],p[6])
        for x,y,c in ((49,145,"#a04d64"),(151,149,"#a74353"),(251,144,"#bd604d"),
                      (277,151,"#793958"),(330,151,"#844068")):
            cabin(d,x,y,c)
        for x in range(360):
            y=int(148+4*sin(x*pi/45))
            d.line((x,y,x,231),p[10] if x%19 else p[11])
            d.line((x,y+3,x,231),p[11])
            d.line((x,y+13,x,231),p[12])
        for x in (26,75,180,224,310):
            fir(d,x,159,30,"#102d49","#18605f",WHITE)
    else:
        for x,y,r in ((31,149,17),(143,156,25),(215,145,13),(327,155,28)):
            d.ellipse((x-r,y-4,x+r,y+5),p[6])
            d.ellipse((x-r,y-4,x+r,y+3),p[9])
            d.ellipse((x-r+6,y-2,x+r-4,y+2),p[5])
        for i in range(65):
            x,y=rng.randrange(360),rng.randint(145,180)
            d.line((x,y,x+rng.randrange(1,9),y),p[9])
    return im


def landscapes(name):
    winter = name == "christmas"
    result = {}
    for phase,p in enumerate(CHRISTMAS if winter else MOON):
        result["sky%d"%phase] = sky(p,winter)
        rng = Random(76)
        for i in range(48):
            im = Image.new("RGB",(2,182),p[-1])
            d = ImageDraw.Draw(im)
            for k,y in enumerate((0,5,10,18,33,58)):
                y += 0 if k==0 else int(2*sin((i+k)*pi/8)+sin(i*pi/4))
                d.rectangle((0,y,1,181),p[10+k])
            for _ in range(12):
                x,y = rng.randrange(2),rng.randint(9,65)
                d.point((x,y),p[rng.choice((11,12,14))])
            if not winter and i%16 in (3,4,5,6):
                d.line((0,5,1,5),p[14])
                d.line((0,6,1,6),p[12])
            result["d%d_%d"%(phase,i)] = im
    return result


def props():
    art = {}
    def sprite(name,w,h):
        art[name] = Image.new("RGB",(w,h))
        return ImageDraw.Draw(art[name])
    d = sprite("tree",31,54)
    fir(d,15,53,47,INK,"#087057",WHITE)
    for row,y in enumerate((17,27,39)):
        for j in range(-row-1,row+2):
            x = 15 + j*4
            c = ("#ff356c","#ffe342","#24e4ed")[(row+j)%3]
            d.ellipse((x-1,y-1-abs(j),x+1,y+1-abs(j)),c)
    d.polygon([(15,0),(17,4),(21,4),(18,7),(19,11),(15,9),(11,11),(12,7),(9,4),(13,4)],"#ffe342")
    star(d,15,6,WHITE)
    d = sprite("gift",20,20)
    d.rectangle((1,6,18,19),INK)
    d.rectangle((2,7,17,18),"#e92156")
    d.rectangle((2,7,17,10),"#ff769b")
    d.rectangle((8,6,11,18),"#ffca22")
    for x in (4,10):
        d.ellipse((x,1,x+5,6),outline="#ffe342",width=2)
    d = sprite("cane",16,29)
    for c,w in ((INK,8),(WHITE,6)):
        d.arc((1,0,15,16),180,360,c,width=w)
        d.line((4,8,4,28),c,width=w)
    for y in range(9,28,6):
        d.line((2,y,6,y+2),"#e92156",width=3)
    d.line((9,1,8,5),"#e92156",width=3)
    d = sprite("rocket",25,49)
    for x in (1,16):
        d.polygon([(x,48),(x+7,48),(x+7,26),(x,37)],"#ff285d")
    d.polygon([(6,41),(6,11),(12,0),(18,11),(18,41)],WHITE)
    d.rectangle((15,11,18,41),"#9bb2e6")
    d.polygon([(6,12),(12,0),(18,12)],"#ff285d")
    d.rectangle((7,38,17,41),"#ff285d")
    d.rectangle((8,42,16,45),INK)
    d.ellipse((7,16,17,26),INK)
    d.ellipse((9,18,15,24),"#24e4ed")
    d.rectangle((10,19,12,20),WHITE)
    d = sprite("flag",23,32)
    d.line((1,1,1,31),WHITE,width=2)
    d.polygon([(2,1),(12,3),(22,1),(22,15),(12,17),(2,15)],"#ff285d")
    d.polygon([(11,4),(16,4),(13,9),(17,9),(9,15),(11,10),(7,10)],"#ffe342")
    d = sprite("rock",22,13)
    d.polygon([(0,12),(5,4),(14,0),(21,6),(21,12)],"#515583")
    d.polygon([(0,12),(5,4),(14,0),(9,9)],"#b5aada")
    d.polygon([(9,9),(14,0),(21,6)],"#797fa6")
    return art
