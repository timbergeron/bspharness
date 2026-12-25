"""Painted carvings, flagstones and edge growth for the detail pass.

The Quake Champions arena never shows a clean ornament: raised strokes keep
only traces of faded red, recesses are verdigris, and corners are chipped back
to grey stone. Every motif here is an original height field lit once from the
upper left, then aged with the temple's own stone and moss samples.
"""

from array import array
from math import cos, hypot, pi, sin
from random import Random

from maps.awoken.masonry import CELL, KNEE, SIZE, Canvas, cell, clamp, curve, fractal, pcell, raw, write

# Strokes on a unit square, y down. Angular, but walked with a round chisel.
GLYPHS = (
    (((.16,.18),(.84,.18),(.84,.82),(.30,.82),(.30,.48),(.58,.48)),((.12,.42),(.12,.60))),
    (((.84,.16),(.16,.16),(.16,.50),(.84,.50),(.84,.84),(.16,.84)),((.50,.30),(.84,.30)),((.16,.68),(.50,.68))),
    (((.82,.16),(.18,.16),(.18,.84),(.82,.84),(.82,.60)),((.44,.38),(.82,.38)),((.44,.38),(.44,.60),(.58,.60))),
    (((.16,.84),(.16,.16),(.62,.16),(.62,.58),(.40,.58),(.40,.40)),((.84,.16),(.84,.84),(.38,.84))),
)


def reach(strokes, x, y):
    """Distance from a point to the nearest stroke."""
    best = 9.0
    for line in strokes:
        for (ax,ay),(bx,by) in zip(line,line[1:]):
            dx,dy = bx-ax,by-ay
            t = ((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)
            t = 0 if t < 0 else 1 if t > 1 else t
            d = hypot(x-ax-t*dx,y-ay-t*dy)
            if d < best:
                best = d
    return best


def level(sample):
    """Mean brightness, so every sample can be brought to one level."""
    picks = range(0,3*CELL*CELL,3*977)
    return sum(0.3*sample[i]+0.59*sample[i+1]+0.11*sample[i+2] for i in picks)/len(picks)


def shoulder(d, soft):
    """0 outside, 1 inside, with a rounded lip of the given width."""
    t = d/soft
    return 0 if t <= 0 else 1 if t >= 1 else t*(2-t)


def carve(masters, target, width, height, relief, paint, moss_line=0.60, seed=0, scale=None):
    """Light and age a height field.

    relief(x,y) gives (height 0..1, stroke 0..1, clearance): stroke marks what
    was once painted, clearance is the distance to the nearest raised edge.
    """
    stone,moss = cell(masters,"relic",0,1),pcell(masters,"parity_stone",1,0)
    gain = 124/level(stone)
    grain,wear,damp,chips = (fractal(44,900+seed,4),fractal(9,930+seed,5),
                             fractal(6,960+seed,5),fractal(26,990+seed,3))
    heights,marks,gaps = (array("f",bytes(4*width*height)) for _ in range(3))
    for y in range(height):
        for x in range(width):
            p,n = y*width+x,(y%SIZE)*SIZE+x%SIZE
            h,s,gap = relief(x+(grain[n]-0.5)*7,y+(grain[(n+SIZE*331)%(SIZE*SIZE)]-0.5)*7)
            # Lost corners: a chip lowers raised work but never fills a recess.
            loss = max(0,chips[n]-0.60)*2.6
            heights[p],marks[p],gaps[p] = h-loss*h*0.55,s,gap
    image = bytearray(3*width*height)
    red,verdigris = paint
    for y in range(height):
        for x in range(width):
            p,n = y*width+x,(y%SIZE)*SIZE+x%SIZE
            h,s = heights[p],marks[p]
            dx = heights[y*width+min(width-1,x+3)]-heights[y*width+max(0,x-3)]
            dy = heights[min(height-1,y+3)*width+x]-heights[max(0,y-3)*width+x]
            k = 3*((y%CELL)*CELL+x%CELL)
            r,g,b = (stone[k+i]*gain for i in range(3))
            gray = 0.3*r+0.59*g+0.11*b
            tone = gray/124
            r,g,b = (gray+(q-gray)*0.45 for q in (r,g,b))
            low = max(0,min(1,(0.46-h)/0.22))
            # Copper salts pool in the recess and creep a little up its walls.
            salts = low*(0.62+0.38*min(1,wear[(n+SIZE*400)%(SIZE*SIZE)]*1.5))
            r,g,b = (q+(v*tone-q)*salts for q,v in zip((r,g,b),verdigris))
            # Paint survives in patches on the flat of the raised strokes.
            kept = s*max(0,min(1,(wear[n]-0.37)*4.2))*(0.50+0.50*grain[n])
            r,g,b = (q+(v*tone-q)*kept*0.80 for q,v in zip((r,g,b),red))
            light = 1-max(-0.42,min(0.55,(dx+dy*1.35)*0.95))
            shade = (0.66+0.36*h)*(1-0.42*low*max(0,1-gaps[p]))
            green = (damp[n]-moss_line)*4.6+0.55*low*(damp[n]-0.42)*2
            light *= shade*(0.88+0.24*grain[n])
            r,g,b = r*light,g*light,b*light
            if green > 0:
                cover = min(0.88,green)
                mr,mg,mb = moss[k],moss[k+1],moss[k+2]
                lum = 0.3*mr+0.59*mg+0.11*mb
                lift = 0.60+0.40*light
                r += ((lum+(mr-lum)*0.70)*lift*0.94-r)*cover
                g += ((lum+(mg-lum)*0.70)*lift-g)*cover
                b += ((lum+(mb-lum)*0.70)*lift+4-b)*cover
            image[3*p:3*p+3] = bytes((clamp(r),clamp(g),clamp(b)))
    write(target,image,width,height,scale=scale)


RED,COPPER = (142,74,55),(62,106,90)


def cartouche(masters, target, cells, seed=0):
    """A column of framed glyph blocks; no two neighbors are the same."""
    size = 512
    def relief(x, y):
        index = min(len(cells)-1,max(0,int(y//size)))
        u,v = x/size*2-1,(y-index*size)/size*2-1
        a,b = abs(u),abs(v)
        rim = max(a,b)
        if rim > 0.93:
            return 0.62*shoulder(1-rim,0.05)+0.10,0,1
        octagon = max(a,b,(a+b)/1.42)
        frame = 0.075-abs(octagon-0.80)
        stroke = 0.092-reach(GLYPHS[cells[index]],(u/0.66+1)/2,(v/0.66+1)/2)*1.32 if octagon < 0.76 else -1
        d = max(frame,stroke)
        raised = shoulder(d,0.045)
        outside = octagon > 0.90          # stone spandrels around the frame
        h = 0.14+0.76*raised if not outside or raised else 0.50
        return h,raised,min(1,max(0,-d)/0.10)
    carve(masters,target,size,size*len(cells),relief,(RED,COPPER),0.64,seed,(256,256*len(cells)))


def medallion(masters, target):
    """A great square panel: a border of glyphs round one quiet tablet."""
    size = SIZE
    quadrant = (((.16,.95),(.16,.46),(.46,.46),(.46,.16),(.95,.16)),((.74,.95),(.74,.74),(.95,.74)))
    def relief(x, y):
        u,v = x/size*2-1,y/size*2-1
        a,b = abs(u),abs(v)
        rim = max(a,b)
        if rim > 0.955:
            return 0.80*shoulder(1-rim,0.02)+0.08,0,1
        if rim > 0.735:                    # thirty-two carved blocks
            step = 0.95*2/9
            i,j = (min(8,max(0,int((q+0.95)/step))) for q in (u,v))
            s,t = (u+0.95)/step-i,(v+0.95)/step-j
            edge = min(s,t,1-s,1-t)
            stroke = 0.088-reach(GLYPHS[(i*3+j)%4],s*1.28-0.14,t*1.28-0.14)
            face = 0.34+0.10*shoulder(edge,0.08) if edge > 0.035 else 0.08
            raised = shoulder(stroke,0.05)
            return max(face,0.34+0.56*raised),raised,min(1,max(0,-stroke)/0.14)
        if rim > 0.365:                    # plain field, laid as eight slabs
            joint = min(abs(a-b)*0.7 if min(a,b) > 0.365 else 9,abs(min(a,b)-0.365),0.705-rim,rim-0.365)
            return 0.38+0.20*shoulder(joint-0.004,0.03),0,1
        if rim > 0.315:
            return 0.20+0.75*shoulder(0.025-abs(rim-0.340),0.02),0.5,1
        d = 0.062-reach(quadrant,a/0.315,b/0.315)
        q = 0.16-(a+b)/0.315
        raised = max(shoulder(d,0.045),shoulder(q,0.06))
        return 0.30+0.55*raised,0,min(1,max(0,-d)/0.12)
    carve(masters,target,size,size,relief,((122,96,80),(74,100,90)),0.60,40)


def braid(masters, target):
    """Stone straps plaited over and under, as on the great piers."""
    size = 512
    def relief(x, y):
        p,q = (x+y)/size,(x-y)/size
        lift = 0.19*cos(pi*(p-0.5))*cos(pi*(q-0.5))
        best,gap = 0.0,1.0
        for lane,height in ((q,0.66+lift),(p,0.66-lift)):
            d = 0.385-abs(lane%1-0.5)
            gap = min(gap,max(0,-d))
            # A strap has a rolled edge and one incised line down each side.
            body = shoulder(d,0.10)*height*(1-0.16*shoulder(0.020-abs(d-0.115),0.014))
            best = max(best,body)
        return max(0.10,best),0,min(1,gap/0.08)
    carve(masters,target,size,size,relief,(RED,COPPER),0.62,60,(512,512))


def flags(masters, target):
    """Irregular polygon paving with turf in the joints, wrapping both ways."""
    rng = Random(4242)
    count,size = 5,SIZE
    samples = [pcell(masters,"parity_stone",0,0),pcell(masters,"parity_stone",0,1),cell(masters,"relic",0,1)]
    means,moss = [level(s) for s in samples],pcell(masters,"parity_stone",1,0)
    grain,rough,damp,crack = fractal(18,1201,5),fractal(110,1220,3),fractal(6,1233,5),fractal(30,1250,3)
    seeds = {}
    for j in range(count):
        for i in range(count):
            pick = rng.choices((0,1,2),(0.40,0.42,0.18))[0]
            seeds[i,j] = ((i+0.5*(j%2)*0.8+0.3+rng.uniform(-0.36,0.36)),(j+0.5+rng.uniform(-0.34,0.34)),
                          pick,rng.uniform(0.86,1.12),rng.randrange(CELL),rng.randrange(CELL),
                          rng.choice(((1.0,0.99,0.94),(0.97,1.0,0.95),(1.01,0.98,0.95))))
    image = bytearray(3*size*size)
    for y in range(size):
        for x in range(size):
            p = y*size+x
            u = x/size*count+(grain[p]-0.5)*0.16
            v = y/size*count+(grain[(p+size*389)%(size*size)]-0.5)*0.16
            gi,gj = int(u//1),int(v//1)
            first = second = (99.0,0,0,None)
            for j in range(gj-2,gj+3):
                for i in range(gi-2,gi+3):
                    seed = seeds[i%count,j%count]
                    sx,sy = seed[0]+(i-i%count),seed[1]+(j-j%count)
                    d = (sx-u)**2+(sy-v)**2
                    if d < first[0]:
                        first,second = (d,sx,sy,seed),first
                    elif d < second[0]:
                        second = (d,sx,sy,seed)
            # True distance to the shared edge gives joints of even width.
            _,ax,ay,seed = first
            _,bx,by,_ = second
            edge = (second[0]-first[0])/(2*hypot(bx-ax,by-ay))*size/count
            edge -= 5+crack[p]*9
            _,_,pick,tone,ox,oy,tint = seed
            sample = samples[pick]
            k = 3*(((oy+y)%CELL)*CELL+(ox+x)%CELL)
            r,g,b = sample[k],sample[k+1],sample[k+2]
            gray = 0.3*r+0.59*g+0.11*b
            light = 136/means[pick]*tone*(0.88+0.24*grain[p])
            if edge < 0:
                light *= 0.46
            elif edge < 9:
                light *= 0.62+0.46*edge/9
            r,g,b = ((gray+(q-gray)*0.44)*light*t for q,t in zip((r,g,b),tint))
            green = (damp[p]-0.60)*4.8+(rough[p]-0.5)*0.5
            green = max(green,1.25*(1-edge/(5+22*max(0,damp[p]-0.28)))+(rough[p]-0.5)*1.3) if edge < 24 else green
            if green > 0:
                cover = min(0.95,green)
                k = 3*((y%CELL)*CELL+x%CELL)
                mr,mg,mb = moss[k],moss[k+1],moss[k+2]
                gray = 0.3*mr+0.59*mg+0.11*mb
                lift = 1.02+0.30*(rough[p]-0.5)
                r += ((gray+(mr-gray)*0.74)*lift*0.95-r)*cover
                g += ((gray+(mg-gray)*0.74)*lift-g)*cover
                b += ((gray+(mb-gray)*0.74)*lift+2-b)*cover
            image[3*p:3*p+3] = bytes((clamp(r),clamp(g),clamp(b)))
    write(target,image.translate(KNEE))


def fringe(target):
    """Low turf along the foot of a wall; repeats sideways without a seam."""
    rng = Random(1301)
    width,height = 2048,512
    canvas = Canvas(width,height)
    for i in range(760):
        x = rng.uniform(0,width)
        swell = 0.50+0.50*max(0,sin(x/width*2*pi*3+0.8)*0.6+sin(x/width*2*pi*5+2.1)*0.5+0.35)
        tall = rng.random() < 0.10
        length = height*min(0.95,rng.uniform(0.40,0.86)*swell*(1.5 if tall else 1))
        blade = curve((x,height+4),-pi/2+rng.uniform(-0.42,0.42),length,rng.uniform(-0.9,0.9),8)
        w,tone = height*rng.uniform(0.008,0.017),rng.uniform(0.62,1.20)
        color = rng.choice(((116,138,62),(96,124,54),(136,146,76),(84,108,52)))
        for shift in (-width,0,width):
            if -height < x+shift < width+height:
                canvas.strip([(a+shift,b) for a,b in blade],
                             [w*q for q in (1,1,0.98,0.92,0.82,0.66,0.46,0.24,0.03)],
                             tuple(c*tone for c in color),tuple(c*tone*0.66 for c in color))
    # Cushions of moss hide where the blades meet the paving.
    for i in range(150):
        x,r = rng.uniform(0,width),rng.uniform(12,40)
        tone = rng.uniform(0.62,1.0)
        for shift in (-width,0,width):
            if -60 < x+shift < width+60:
                canvas.strip([(x+shift-r,height+2),(x+shift,height-r*0.30),(x+shift+r,height+2)],[r*0.35,r*0.72,r*0.35],
                             (86*tone,106*tone,48*tone),(62*tone,82*tone,38*tone))
    canvas.bleed()
    write(target,canvas.data,width,height,alpha=True,scale=(1024,256))


def turbine(masters, target):
    """An iron-and-bronze floor seal from parity_bronze with selective hub/arc glow."""
    from math import atan2
    size = 512
    art = raw(masters/"parity_bronze.png",size,size,"crop=494:494:521:521")
    inlay = bytearray(3*size*size)
    image = bytearray(3*size*size)
    for y in range(size):
        for x in range(size):
            p = y*size+x
            u,v = (x+0.5)*2/size-1,(y+0.5)*2/size-1
            r,a = hypot(u,v),atan2(v,u)
            ar,ag,ab = art[3*p],art[3*p+1],art[3*p+2]
            # Four interrupted warm amber arcs along the machined inner collar,
            # plus the central four-point compass star glow mask.
            arc = shoulder(0.020-abs(r-0.312),0.011)*shoulder(abs(sin(2*a))-0.18,0.14)
            glint = shoulder(0.145-max(abs(u),abs(v))-3.2*min(abs(u),abs(v)),0.025)
            mark = max(arc,glint)
            image[3*p:3*p+3] = bytes(clamp(c*0.92+d*mark) for c,d in zip((ar,ag,ab),(52,26,8)))
            inlay[3*p:3*p+3] = bytes(clamp(c*mark) for c in (148,78,24))
    write(target,image,size,size)
    write(target.with_name("aw_seal_luma.png"),inlay,size,size)


def jobs(masters, output):
    return {
        "aw_relief_b":(cartouche,(masters,output/"aw_relief_b.png",(0,),3)),
        "aw_relief_a":(cartouche,(masters,output/"aw_relief_a.png",(2,1),5)),
        "aw_cartouche":(cartouche,(masters,output/"aw_cartouche.png",(3,0,1,2),7)),
        "aw_medallion":(medallion,(masters,output/"aw_medallion.png")),
        "aw_braid":(braid,(masters,output/"aw_braid.png")),
        "aw_flags":(flags,(masters,output/"aw_flags.png")),
        "aw_fringe":(fringe,(output/"aw_fringe.png",)),
        "aw_seal":(turbine,(masters,output/"aw_seal.png")),
    }
