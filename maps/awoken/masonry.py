"""Composite irregular masonry, paving and foliage from the temple masters.

Every stone keeps its own native-resolution sample of the original art, so a
256-unit wall has no visible mirror and no stretched detail. The layout is
shared with ruins.py, which raises selected stones as beveled geometry whose
joints coincide with the painted ones. Standard library and FFmpeg only.
"""

from array import array
from functools import lru_cache
from math import atan2, cos, exp, hypot, pi, sin
from random import Random
import struct
import subprocess

SIZE = 1024
REPEAT = 256                      # world units covered by one wall or floor
COURSES = (36,28,44,32,28,40,48)  # bottom of one course is the top of the next
SLABS = (72,56,80,48)


def _split(rng, total, low, high):
    """Random widths that exactly fill one repeat, in multiples of four."""
    while True:
        widths = []
        while sum(widths) < total:
            widths.append(4*rng.randrange(low//4,high//4+1))
        widths[-1] -= sum(widths)-total
        if widths[-1] >= low and len(widths) > 1:
            return widths


@lru_cache(None)
def layout(kind="wall"):
    """Periodic (u0,v0,u1,v1) stones in world units; v runs down the wall."""
    wall = kind=="wall"
    rng = Random(4107 if wall else 911)
    stones,v,previous = [],0,set()
    for height in COURSES if wall else SLABS:
        low,high = (36,92) if wall else (48,108)
        # Reject vertical joints that line up with the course above.
        for _ in range(4000):
            widths,start = _split(rng,REPEAT,low,high),4*rng.randrange(REPEAT//4)
            edges,u = [],start
            for width in widths:
                edges.append(u%REPEAT)
                u += width
            if all(min((a-b)%REPEAT,(b-a)%REPEAT) >= 12 for a in edges for b in previous):
                break
        for u,width in zip(edges,widths):
            stones.append((u,v,u+width,v+height))
        previous = set(edges)
        v += height
    return tuple(stones)


def raw(source, width, height, graph, pix="rgb24"):
    args = ["ffmpeg","-hide_banner","-loglevel","error","-i",str(source),
            "-vf",graph+f",scale={width}:{height}:flags=lanczos,format=gbrp,format={pix}",
            "-frames:v","1","-f","rawvideo","pipe:1"]
    return subprocess.run(args,check=True,stdout=subprocess.PIPE).stdout


def noise(cells, seed, size=SIZE, tall=None):
    """Smooth periodic value noise in 0..255, interpolated by FFmpeg."""
    rng,rows = Random(seed),tall or cells
    grid = [[rng.randrange(256) for _ in range(cells)] for _ in range(rows)]
    data = bytes(grid[y%rows][x%cells] for y in range(3*rows) for x in range(3*cells))
    args = ["ffmpeg","-hide_banner","-loglevel","error","-f","rawvideo","-pixel_format","gray",
            "-video_size",f"{3*cells}x{3*rows}","-i","pipe:0","-vf",
            f"scale={3*size}:{3*size}:flags=bicubic,crop={size}:{size}:{size}:{size}",
            "-frames:v","1","-pix_fmt","gray","-f","rawvideo","pipe:1"]
    return subprocess.run(args,input=data,check=True,stdout=subprocess.PIPE).stdout


def fractal(cells, seed, octaves=4, size=SIZE):
    """Sum of octaves, renormalized to 0..1 floats."""
    total = array("f",bytes(4*size*size))
    weight,norm = 1.0,0.0
    for octave in range(octaves):
        layer = noise(min(size//4,cells<<octave),seed+octave,size)
        for i,value in enumerate(layer):
            total[i] += value*weight
        norm += weight*255
        weight *= 0.55
    low,high = min(total),max(total)
    return array("f",((v-low)/(high-low) for v in total))


def write(path, pixels, width=SIZE, height=SIZE, alpha=False, scale=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    args = ["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format",
            "rgba" if alpha else "rgb24","-video_size",f"{width}x{height}","-i","pipe:0"]
    if scale:
        args += ["-vf",f"scale={scale[0]}:{scale[1]}:flags=area"]
    subprocess.run([*args,"-frames:v","1",str(path)],input=bytes(pixels),check=True)


# Quake doubles a texel under full light. Pale stone above the middle grey
# would burn out in every pool of sun, so its highlights are pressed together.
KNEE = bytes(v if v<=108 else round(108+(v-108)*0.48) for v in range(256))


CELL = 610


def cell(masters, atlas, x, y):
    return raw(masters/(atlas+".png"),CELL,CELL,f"crop={CELL}:{CELL}:{8+627*x}:{8+627*y}")


def pcell(masters, atlas, x, y):
    return raw(masters/(atlas+".png"),CELL,CELL,f"crop=500:500:{6+512*x}:{6+512*y}")


def canal_water(masters, target):
    """Seamless non-mirrored murky olive-jade temple canal water."""
    size,fade = SIZE,112
    full = size+fade
    sample = raw(masters/"parity_water.png",full,full,"format=gbrp")
    ramp = [(i+0.5)/fade for i in range(fade)]
    ramp = [t*t*(3-2*t) for t in ramp]
    def cross(first, second, t):
        return bytes(int(q+(p-q)*t) for p,q in zip(first,second))
    rows = []
    for y in range(full):
        row = sample[3*y*full:3*(y+1)*full]
        left = b"".join(cross(row[3*x:3*x+3],row[3*(x+size):3*(x+size)+3],ramp[x]) for x in range(fade))
        rows.append(left+row[3*fade:3*size])
    wrapped = b"".join(cross(rows[y],rows[y+size],ramp[y]) if y < fade else rows[y] for y in range(size))
    # Subtle QC olive-jade canal grade: luminous enough to show ripples and sky sheen.
    image = bytearray(3*size*size)
    for p in range(size*size):
        r,g,b = wrapped[3*p],wrapped[3*p+1],wrapped[3*p+2]
        gray = 0.3*r+0.59*g+0.11*b
        # Preserve bright pale misty sheen highlights while keeping deep olive body.
        boost = 1.0 + 0.16*max(0.0,(gray-72)/100.0)
        image[3*p]   = clamp((gray+(r-gray)*0.92)*0.94*boost)
        image[3*p+1] = clamp((gray+(g-gray)*0.96)*1.04*boost)
        image[3*p+2] = clamp((gray+(b-gray)*0.86)*0.90*boost)
    write(target,image,size,size)


def clamp(value):
    return 0 if value < 0 else 255 if value > 255 else int(value)


def grade(r, g, b, saturation, gain=1.0, tint=(1,1,1)):
    gray = 0.3*r+0.59*g+0.11*b
    return tuple((gray+(c-gray)*saturation)*gain*t for c,t in zip((r,g,b),tint))


# Mean level of each sample keeps neighboring stones in one tonal family.
FINISH = {
    #        moss threshold, joint moss, gain, wetness
    "wall_base":(0.55,0.62,1.06,0.0), "wall_moss":(0.39,0.85,1.06,0.0),
    "floor_base":(0.61,0.70,1.08,0.0), "floor_moss":(0.47,1.00,1.07,0.0),
    "floor_wet":(0.58,0.80,0.88,1.0),
}


def masonry(masters, target, finish):
    """One seamless course set: chipped shoulders, dark joints, settled moss."""
    wall = finish.startswith("wall")
    stones = layout("wall" if wall else "floor")
    threshold,joint_moss,gain,wet = FINISH[finish]
    limestone = pcell(masters,"parity_stone",0,0)
    worn = cell(masters,"relic",0,1)
    cliff = pcell(masters,"parity_stone",0,1) if not wall else cell(masters,"water",0,1)
    moss = pcell(masters,"parity_stone",1,0)
    chips,large = fractal(48,31,3),fractal(5,77,5)
    grime = fractal(9,140,4)
    scale = SIZE//REPEAT
    image = bytearray(3*SIZE*SIZE)
    # Seeds are independent of the finish, so all variants share the stones.
    for index,(u0,v0,u1,v1) in enumerate(stones):
        rng = Random(9000+index*31+(0 if wall else 500))
        width,height = (u1-u0)*scale,(v1-v0)*scale
        sample = rng.choices((limestone,worn,cliff),(0.50,0.32,0.18) if wall else (0.34,0.22,0.44))[0]
        base = 0.0
        for i in range(0,3*CELL*CELL,3*977):
            base += 0.3*sample[i]+0.59*sample[i+1]+0.11*sample[i+2]
        base /= len(range(0,3*CELL*CELL,3*977))
        level = (126 if wall else 132)*rng.uniform(0.84,1.15)*gain/base
        tint = rng.choice(((1.0,0.99,0.95),(0.97,1.0,0.96),(1.0,0.985,0.98),(0.96,1.0,0.98)))
        # Each stone fits inside its sample, so no reflection line shows.
        flip = rng.random()<0.5
        ox,oy = rng.randrange(CELL-width),rng.randrange(CELL-height)
        mx,my = rng.randrange(CELL-width),rng.randrange(CELL-height)
        settle = rng.uniform(-0.10,0.13)
        for y in range(height):
            py = (v0*scale+y)%SIZE
            row = py*SIZE
            dy = y+0.5 if y < height/2 else height-y-0.5
            for x in range(width):
                p = row+(u0*scale+x)%SIZE
                dx = x+0.5 if x < width/2 else width-x-0.5
                chip = chips[p]
                # Rounded corner distance, eroded by the chip field.
                if dx < 15 and dy < 15:
                    d = 15-hypot(15-dx,15-dy)
                else:
                    d = dx if dx < dy else dy
                d -= chip*chip*8.5
                q = 3*((oy+y)*CELL+ox+(width-1-x if flip else x))
                r,g,b = sample[q],sample[q+1],sample[q+2]
                gray = 0.3*r+0.59*g+0.11*b
                tone = level*(0.86+0.28*grime[p])
                r,g,b = ((gray+(k-gray)*0.44)*tone*t for k,t in zip((r,g,b),tint))
                if d < 1.5:
                    shade = (0.44 if wall else 0.52)+0.05*max(d,-1)
                elif d < 8:
                    t = (d-1.5)/6.5
                    # Light rolls over the upper shoulder on walls.
                    if wall:
                        edge = 1.20 if dy==d+chip*chip*8.5 and y < height/2 else 0.70 if y > height/2 and dy < dx else 0.92
                    else:
                        edge = 1.05
                    shade = 0.60+(edge-0.60)*min(1,t*2.2) if t < 0.45 else edge+(1-edge)*(t-0.45)/0.55
                else:
                    shade = 1.0
                    if wall:
                        shade -= 0.13*max(0,(y/height-0.55))
                # Velvety temple moss gathers on upper ledges and creeps from joints.
                up = (1-y/height)**1.35 if wall else 0.5
                m = large[p]*0.80+chip*0.18+(0.16*up if wall else 0)+settle
                if d < 7:
                    m += joint_moss*0.24*(1-max(d,0)/7)
                cover = (m-threshold)*5.0
                if cover > 0:
                    cover = min(0.94,cover)
                    q = 3*((my+y)*CELL+mx+x)
                    mr,mg,mb = moss[q],moss[q+1],moss[q+2]
                    gray = 0.3*mr+0.59*mg+0.11*mb
                    lift = 1.04*gain
                    r += ((gray+(mr-gray)*0.76)*lift*0.92-r)*cover
                    g += ((gray+(mg-gray)*0.76)*lift*1.02-g)*cover
                    b += ((gray+(mb-gray)*0.76)*lift*0.92+2-b)*cover
                    shade += (1-shade)*0.32*cover
                if wet:
                    sheen = grime[p]
                    # Damp slate puddle sheen: cool pale misty highlights beside dark wet stone.
                    puddle = max(0.0,(sheen-0.56)/0.44)
                    shade *= 0.66+0.42*sheen+0.26*puddle*puddle
                    r *= 0.90+0.04*puddle
                    g *= 1.03+0.05*puddle
                    b *= 1.11+0.07*puddle
                elif not wall:
                    # Subtle damp temple floor sheen even on dry walkways.
                    puddle = max(0.0,(grime[p]-0.64)/0.36)
                    if puddle > 0:
                        shade *= 1.0+0.12*puddle*puddle
                        b *= 1.0+0.05*puddle
                p *= 3
                image[p],image[p+1],image[p+2] = clamp(r*shade),clamp(g*shade),clamp(b*shade)
    write(target,image.translate(KNEE))


def plain(masters, target, kind):
    """Jointless dressed stone for trim, and rougher stone for loose blocks."""
    limestone,worn = pcell(masters,"parity_stone",0,0),cell(masters,"relic",0,1)
    moss,cliff = pcell(masters,"parity_stone",1,0),cell(masters,"water",0,1)
    block = kind!="trim"
    a_source,b_source = (worn,cliff) if block else (limestone,worn)
    # Cross-fade each sample into its own far edge. Mirroring would be simpler
    # but leaves symmetrical stains that read as faces on tall pillars.
    period,fade = SIZE//2,90
    def tile(sample):
        """A 512-pixel wrap of the sample with no reflection."""
        ramp = [(i+0.5)/fade for i in range(fade)]
        ramp = [t*t*(3-2*t) for t in ramp]
        def cross(first, second, t):
            return bytes(int(q+(p-q)*t) for p,q in zip(first,second))
        rows = []
        for y in range(period+fade):
            row = sample[3*y*CELL:3*(y+1)*CELL]
            left = b"".join(cross(row[3*x:3*x+3],row[3*(x+period):3*(x+period)+3],ramp[x]) for x in range(fade))
            rows.append(left+row[3*fade:3*period])
        return b"".join(cross(rows[y],rows[y+period],ramp[y]) if y < fade else rows[y] for y in range(period))
    def reader(dx, dy):
        return lambda x,y: 3*(((y+dy)%period)*period+(x+dx)%period)
    a_source,b_source,moss = tile(a_source),tile(b_source),tile(moss)
    ra,rb,rm = reader(0,0),reader(391,187),reader(212,340)
    field,stain = fractal(7,301,4),fractal(4,350,5)
    streak = noise(96,391,SIZE,3)
    patch = fractal(6,402 if block else 455,5)
    def level(sample):
        values = [0.3*sample[i]+0.59*sample[i+1]+0.11*sample[i+2] for i in range(0,len(sample)-2,3*991)]
        return (128 if block else 131)/(sum(values)/len(values))
    la,lb = level(a_source),level(b_source)
    image = bytearray(3*SIZE*SIZE)
    threshold = {"worn":0.50,"mossy":0.27}.get(kind,0.71)
    for y in range(SIZE):
        for x in range(SIZE):
            p = y*SIZE+x
            i,j = ra(x,y),rb(x,y)
            w = (field[p]-0.5)*6+0.5
            w = 0 if w < 0 else 1 if w > 1 else w
            r = a_source[i]*la*(1-w)+b_source[j]*lb*w
            g = a_source[i+1]*la*(1-w)+b_source[j+1]*lb*w
            b = a_source[i+2]*la*(1-w)+b_source[j+2]*lb*w
            gray = 0.3*r+0.59*g+0.11*b
            # Mineral run-off varies across a block even in flat shade.
            tone = (0.79+0.43*stain[p])*(1-0.18*(streak[p]/255)**2)
            r,g,b = (gray+(r-gray)*0.48)*tone,(gray+(g-gray)*0.48)*tone,(gray+(b-gray)*0.48)*tone*0.985
            cover = (patch[p]-threshold)*4.6
            if cover > 0:
                cover = min(0.9,cover)
                k = rm(x,y)
                mr,mg,mb = moss[k],moss[k+1],moss[k+2]
                gray = 0.3*mr+0.59*mg+0.11*mb
                r += ((gray+(mr-gray)*0.7)*0.98-r)*cover
                g += ((gray+(mg-gray)*0.7)*1.04-g)*cover
                b += ((gray+(mb-gray)*0.7)*1.1+4-b)*cover
            image[3*p],image[3*p+1],image[3*p+2] = clamp(r),clamp(g),clamp(b)
    write(target,image.translate(KNEE))


def fibrous(masters, target, kind):
    """Bark, silvered planks and terracotta: stretched grain over real detail."""
    size = 512
    detail = raw(masters/"water.png",size,size,
                 f"crop=150:{CELL}:200:635" if kind!="clay" else "crop=420:420:40:40")
    moss = raw(masters/"stone.png",size,size,f"crop=512:512:660:660")
    grain,ring = noise(170,601,size,9),noise(26,633,size,3)
    fine,patch = fractal(80,655,3,size),fractal(5,671,5,size)
    image = bytearray(3*size*size)
    for y in range(size):
        # Cross-fade detail and moss at the wrap so the tile has no seam.
        for x in range(size):
            p = y*size+x
            g,h,f,m = grain[p]/255,ring[p]/255,fine[p],patch[p]
            fade = min(1,min(x,size-1-x,y,size-1-y)/40)
            dr,dg,db = detail[3*p:3*p+3]
            rough = 1+((0.3*dr+0.59*dg+0.11*db)/105-1)*fade*0.8
            if kind=="bark":
                ridge = 1-abs(2*h-1)
                # Smooth, silvered fig bark: broad folds, faint grain, lichen.
                v = (0.52+0.20*ridge*ridge+0.13*g*g+0.26*f)*(0.55+0.45*rough)
                color = (166*v,162*v,143*v)
                green = max(0,min(0.70,(m-0.66)*4))
            elif kind=="plank":
                board = x%128                # four boards per repeat
                edge = min(board,127-board)
                shade = 0.18 if edge < 3 else 0.68 if edge < 6 else 1
                v = (0.50+0.44*g*g+0.20*h+0.12*f)*shade*(0.86+0.07*((x//128*37)%4))*(0.6+0.4*rough)
                color = (128*v,125*v,104*v)
                green = max(0,min(0.7,(m-0.60)*4))*shade
            else:                            # clay: fine turning lines
                v = (0.70+0.26*f+0.14*m)*(0.96+0.04*sin(y*pi/8))*(0.45+0.55*rough)
                color = (172*v,138*v,104*v)
                green = max(0,min(0.6,(m-0.68)*4))
            k = [90+(c-90)*fade for c in moss[3*p:3*p+3]]
            image[3*p:3*p+3] = bytes(clamp(c+(q*0.95-c)*green) for c,q in zip(color,(k[0]*0.9,k[1],k[2]*0.9)))
    write(target,image,size,size)


def glow(masters, target, luma, kind):
    """Cyan inlays cut from the original fret, with a matching emissive mask."""
    if kind=="pad":
        width,height = 512,512
        art = raw(masters/"stone.png",width,height,f"crop={CELL}:{CELL}:8:635")
    else:
        width,height = (512,128) if kind=="light" else (256,512)
        motif = "crop=596:392:643:748,scale=256:128:flags=lanczos"
        crop = motif+",split[a][b];[a][b]hstack" if kind=="light" else motif.replace("256:128","512:256")+",transpose=1"
        art = raw(masters/"frieze.png",width,height,crop)
        stone = raw(masters/"water.png",width,height,f"crop={CELL}:{CELL}:635:635")
    image,light = bytearray(3*width*height),bytearray(3*width*height)
    for p in range(width*height):
        x,y = p%width,p//width
        r,g,b = art[3*p:3*p+3]
        if kind=="pad":
            glowing = max(0,min(1,(b-r-70)/90))
            colors = (r,g,b)
        else:
            glowing = max(0,min(1,(g-34)/42))
            border = min(x,y,width-1-x,height-1-y)
            frame = border < 11
            glowing *= 0 if frame else 1
            s = stone[3*p:3*p+3]
            shade = (1.35 if frame else 0.42)*(0.5 if border<2 or 9<=border<12 else 1)
            relief = 0.45+0.8*g/128
            # The bezel is aged metal. Only the narrow cuts catch blue light.
            colors = tuple(c*shade*(1-glowing)+q*relief*glowing for c,q in zip(s,(18,44,64)))
        image[3*p:3*p+3] = bytes(clamp(c) for c in colors)
        light[3*p:3*p+3] = bytes(clamp(c*glowing) for c in ((36,150,205) if kind=="pad" else (5,20,37) if kind=="light" else (6,26,47)))
    write(target,image,width,height)
    write(luma,light,width,height)


def rift(target):
    """Branching plasma for the teleporter film; warped by the liquid shader."""
    size = 512
    layers = [fractal(5,801,4,size),fractal(7,841,4,size),fractal(3,871,3,size)]
    image = bytearray(3*size*size)
    for p in range(size*size):
        a,b,c = (layer[p] for layer in layers)
        u,v = ((p%size+0.5)/size-0.5)*2, ((p//size+0.5)/size-0.5)*2
        # Center a quiet pool in each opening. Broken blue filaments close
        # into a rim, with rare fine branches extending toward the center.
        radius = (u**4+v**4)**0.25
        rim = exp(-((radius-0.85+0.15*(b-0.5))*7)**2)
        field = min(1,0.045+0.92*rim+0.30*max(0,c-0.50))
        branch = exp(-((a-0.49)*46)**2)+0.57*exp(-((b-0.56)*55)**2)
        bolt = branch*field
        halo = field*exp(-((a-0.49)*10)**2)
        image[3*p:3*p+3] = bytes(clamp(q) for q in
            (3+145*bolt**1.7+9*halo,9+18*c+38*rim+49*halo+186*bolt,
             12+31*c+78*rim+81*halo+205*bolt))
    write(target,image,size,size)


class Canvas:
    """A tiny supersampled painter for alpha foliage cards."""
    def __init__(self, width, height):
        self.width,self.height = width,height
        self.data = bytearray(4*width*height)

    def strip(self, points, widths, color, edge):
        """Tapered ribbon through points, shaded from midrib to margin."""
        for (ax,ay),(bx,by),wa,wb in zip(points,points[1:],widths,widths[1:]):
            dx,dy = bx-ax,by-ay
            length = hypot(dx,dy)
            if length < 0.01:
                continue
            reach = max(wa,wb)+1
            x0,x1 = int(max(0,min(ax,bx)-reach)),int(min(self.width-1,max(ax,bx)+reach))
            y0,y1 = int(max(0,min(ay,by)-reach)),int(min(self.height-1,max(ay,by)+reach))
            ux,uy = dx/length,dy/length
            for y in range(y0,y1+1):
                for x in range(x0,x1+1):
                    t = (x-ax)*ux+(y-ay)*uy
                    if t < -1 or t > length+1:
                        continue
                    side = (x-ax)*-uy+(y-ay)*ux
                    width = wa+(wb-wa)*max(0,min(1,t/length))
                    if abs(side) > width:
                        continue
                    k = abs(side)/max(width,0.01)
                    light = (1.10 if side < 0 else 0.84)*(1.12-0.30*k)
                    if k < 0.12:
                        light *= 1.18
                    i = 4*(y*self.width+x)
                    self.data[i:i+4] = bytes((clamp((color[0]+(edge[0]-color[0])*k)*light),
                                              clamp((color[1]+(edge[1]-color[1])*k)*light),
                                              clamp((color[2]+(edge[2]-color[2])*k)*light),255))

    def bleed(self):
        """Extend leaf color under transparent texels to stop dark mip halos."""
        color = [0,0,0]
        count = 0
        for i in range(0,len(self.data),4*7):
            if self.data[i+3]:
                count += 1
                for k in range(3):
                    color[k] += self.data[i+k]
        fill = bytes(c//max(1,count) for c in color)+b"\0"
        for i in range(0,len(self.data),4):
            if not self.data[i+3]:
                self.data[i:i+4] = fill


def curve(start, angle, length, bend, steps=14):
    points = [start]
    x,y = start
    for i in range(steps):
        a = angle+bend*(i/steps)**1.4
        x += cos(a)*length/steps
        y += sin(a)*length/steps
        points.append((x,y))
    return points


def frond(canvas, start, angle, length, bend, rng, color, width=1.0):
    """Feather-palm leaf with paired drooping leaflets."""
    rib = curve(start,angle,length,bend,26)
    for i in range(2,26):
        t = i/26
        (x,y),(px,py) = rib[i],rib[i-1]
        heading = atan2(y-py,x-px)
        size = length*0.40*sin(pi*min(1,0.16+t*0.86))**0.8*rng.uniform(0.86,1.12)
        for side in (-1,1):
            spread = heading+side*(1.02-0.42*t)+rng.uniform(-0.08,0.08)
            leaf = curve((x,y),spread,size,0.55 if cos(spread)>0 else -0.55,7)
            w = length*0.0085*width
            tone = rng.uniform(0.78,1.18)
            canvas.strip(leaf,[w*k for k in (0.5,0.95,1,0.9,0.72,0.5,0.28,0.04)],
                         tuple(c*tone for c in color),tuple(c*tone*0.72 for c in color))
    canvas.strip(rib,[length*0.009*(1-0.8*i/26) for i in range(27)],(128,132,74),(92,98,50))


def pinnate(target):
    """One feather-palm leaf, base at the bottom, midrib up the center.

    Geometry folds and arches it, so the art stays straight and flat-lit.
    """
    rng = Random(61)
    width,height = 896,1792
    canvas = Canvas(width,height)
    base,length = height-6,height*0.985
    count = 50
    for i in range(count):
        t = (i+0.6)/count
        y = base-length*(0.07+0.915*t)
        # Short at the stalk, longest at a third, a narrow tip.
        size = width*0.54*min(1,0.42+2.3*t)*(1-t**2.6)**0.75+width*0.05
        for side in (-1,1):
            reach = size*rng.uniform(0.88,1.06)
            if rng.random()<0.05:
                reach *= 0.62                # an occasional torn leaflet
            angle = -pi/2+side*(1.20-0.72*t+rng.uniform(-0.05,0.05))
            leaf = curve((width/2,y+rng.uniform(-5,5)),angle,reach,side*rng.uniform(0.02,0.30),9)
            w = height*0.0088*rng.uniform(0.88,1.1)*(1-0.45*t)
            tone = rng.uniform(0.80,1.16)
            color = (128+rng.uniform(-8,14),164,96)
            canvas.strip(leaf,[w*k for k in (0.45,0.85,1,1,0.94,0.82,0.64,0.42,0.2,0.03)],
                         tuple(c*tone for c in color),tuple(c*tone*0.70 for c in color))
    canvas.strip([(width/2,base-length*k/20) for k in range(21)],
                 [height*0.0066*(1-0.86*k/20) for k in range(21)],(142,140,78),(98,102,52))
    canvas.bleed()
    write(target,canvas.data,width,height,alpha=True,scale=(512,1024))


def foliage(target, kind):
    rng = Random({"canopy":29,"grass":43}[kind])
    size = 1536
    canvas = Canvas(size,size)
    if kind=="grass":
        for i in range(150):
            x = size*(0.05+0.9*rng.random())
            height = size*rng.uniform(0.22,0.86)*(1-0.62*abs(x/size-0.5))
            angle = -pi/2+rng.uniform(-0.55,0.55)
            blade = curve((x,size-2),angle,height,rng.uniform(-0.9,0.9),12)
            depth = 0.60+0.40*i/149
            w = size*rng.uniform(0.0035,0.0085)
            color = tuple(c*depth*rng.uniform(0.86,1.12) for c in (112,140,58))
            canvas.strip(blade,[w*(1-(k/12)**1.6)+0.4 for k in range(13)],color,tuple(c*0.7 for c in color))
        for i in range(5):
            frond(canvas,(size*rng.uniform(0.32,0.68),size-3),-pi*rng.uniform(0.12,0.88),
                  size*rng.uniform(0.22,0.38),rng.choice((-1,1))*rng.uniform(0.2,0.8),rng,(98,130,56),1.5)
    else:
        # Layered boughs with broad leaves. The open gaps shape the sunlight.
        for branch in range(17):
            start = (size*rng.random(),size*rng.random())
            bough = curve(start,rng.uniform(0,2*pi),size*rng.uniform(0.35,0.6),rng.uniform(-1.2,1.2),20)
            canvas.strip(bough,[7*(1-0.8*k/20)+1 for k in range(21)],(92,84,58),(58,54,38))
            for k,(x,y) in enumerate(bough):
                for _ in range(8):
                    angle = rng.uniform(0,2*pi)
                    base = (x+cos(angle)*(reach:=rng.uniform(4,150)),y+sin(angle)*reach)
                    length = size*rng.uniform(0.032,0.060)
                    leaf = curve(base,angle,length,rng.uniform(-0.6,0.6),6)
                    tone = rng.uniform(0.62,1.16)
                    w = length*0.21
                    if not all(4 < q < size-4 for point in leaf for q in point):
                        continue
                    canvas.strip(leaf,[w*q for q in (0.25,0.85,1,0.88,0.6,0.28,0.03)],
                                 tuple(c*tone for c in (124,160,76)),tuple(c*tone*0.78 for c in (124,160,76)))
    canvas.bleed()
    write(target,canvas.data,size,size,alpha=True,scale=(1024,1024))


def tuft(target):
    """Two sprays side by side: grass, and grass with fern.

    Every blade starts at one narrow root in the middle of the foot, so a card
    never shows a straight bottom edge, and arches outward to fill its width.
    """
    rng = Random(47)
    size = 1024
    canvas = Canvas(2*size,size)
    for half in range(2):
        middle = size*(half+0.5)
        def inside(points):
            """Each facet is a triangle: art past its sides would be cut off."""
            return all(y > 5 and abs(x-middle) < 0.5*(size-y)-4 or y > size*0.93 for x,y in points)
        def spray(count, low, high, thick, dark):
            for i in range(count):
                lean = rng.uniform(-1,1)
                height = size*rng.uniform(low,high)
                w = size*rng.uniform(0.0050,0.0092)*thick
                tone = dark*rng.uniform(0.80,1.14)
                color = tuple(c*tone for c in rng.choice(((146,170,84),(128,162,80),(162,174,98),(140,156,78))))
                for bend in (0.34,0.2,0.08,-0.04,-0.16):
                    blade = curve((middle+lean*8,size-1),-pi/2+lean*0.40,height,lean*bend+rng.uniform(-0.1,0.1),12)
                    if inside(blade):
                        canvas.strip(blade,[w*(0.62+0.9*min(1,k/4)*(1-(k/12)**1.7))*(1 if k < 12 else 0.1)+0.5 for k in range(13)],
                                     color,tuple(c*0.66 for c in color))
                        break
        spray(30,0.34,0.80,1.10,0.62)               # shaded blades behind
        if half:
            for k,lean in enumerate((-0.30,0.28,-0.02)):
                frond(canvas,(middle+lean*size*0.18,size*0.80),-pi/2+lean,size*(0.60-0.05*k),-lean*0.2,
                      rng,tuple(c*(0.84+0.07*k) for c in (124,154,82)),1.6)
        spray(20 if half else 36,0.42,0.99,1.0,1.0)
    # Damp and shaded at the root, so the clump settles into the joint.
    for y in range(int(size*0.80),size):
        k = 1-0.52*((y-size*0.80)/(size*0.20))
        for i in range(4*y*2*size,4*(y+1)*2*size,4):
            if canvas.data[i+3]:
                for c in range(3):
                    canvas.data[i+c] = int(canvas.data[i+c]*k)
    canvas.bleed()
    write(target,canvas.data,2*size,size,alpha=True)


def reed(target):
    """Swamp sedge: stiff, thin blades rising from one root."""
    rng = Random(61)
    width,height = 512,1024
    canvas = Canvas(width,height)
    for i in range(38):
        lean = rng.uniform(-1,1)
        reach = height*rng.uniform(0.46,0.99)
        tone = rng.uniform(0.62,1.08)*(0.75 if i < 18 else 1)
        color = tuple(c*tone for c in rng.choice(((92,108,76),(82,102,72),(102,112,82),(78,98,74))))
        for bend in (0.16,0.05,-0.08,-0.20):
            blade = curve((width/2+lean*6,height-1),-pi/2+lean*0.20,reach,lean*bend+rng.uniform(-0.05,0.05),12)
            # Each facet of a clump is a triangle standing on its point.
            if all(y > 4 and abs(x-width/2) < 0.5*width*(height-y)/height-2 or y > height*0.94 for x,y in blade):
                w = rng.uniform(5.0,8.6)
                canvas.strip(blade,[w*(0.7+0.5*min(1,k/4)*(1-(k/12)**2))*(1 if k < 12 else 0.15)+0.4 for k in range(13)],
                             color,tuple(c*0.66 for c in color))
                break
    canvas.bleed()
    write(target,canvas.data,width,height,alpha=True)


def haze(target):
    """The even, pale green mist that the panorama shows at its horizon."""
    size = 256
    field = fractal(3,907,3,size)
    write(target,b"".join(bytes(clamp(c*(0.965+0.07*v)) for c in (160,193,174)) for v in field),size,size)


def broadleaf(target):
    """A spray of split, heart-shaped leaves for the damp corners."""
    rng = Random(77)
    size = 1024
    canvas = Canvas(size,size)
    # Fanned inside the triangle that one facet of the plant shows.
    for lean,share,big in ((-0.30,0.66,0.25),(0.30,0.60,0.25),(0.02,0.70,0.26),(-0.15,0.40,0.17),(0.17,0.34,0.15)):
        stalk = curve((size*0.5,size-3),-pi/2+lean*1.05,size*share,-lean*0.25,12)
        canvas.strip(stalk,[8-0.40*k for k in range(13)],(106,128,62),(70,92,42))
        x,y = stalk[-1]
        length,heading = size*big*rng.uniform(0.94,1.04),-pi/2+lean*0.9
        ux,uy = cos(heading),sin(heading)
        tone,splits = rng.uniform(0.78,1.14),rng.uniform(4.6,5.4)
        reach = int(length*1.05)
        for py in range(max(0,int(y)-reach),min(size,int(y)+reach)):
            for px in range(max(0,int(x)-reach),min(size,int(x)+reach)):
                along = ((px-x)*ux+(py-y)*uy)/length+0.12
                side = ((py-y)*ux-(px-x)*uy)/length
                if not 0 < along < 1:
                    continue
                width = 0.46*min(1,(along*5.5)**0.5)*(1-along**2.3)**0.8
                k = abs(side)/max(width,0.001)
                # Slits run outward between the side veins.
                rib = (along+abs(side)*0.42)*splits%1
                if k > 1 or k > 0.40 and rib < 0.17:
                    continue
                light = 0.74*tone*(1.10-0.26*k)*(1.10 if side < 0 else 0.88)
                if k < 0.05 or abs(rib-0.58) < 0.035:
                    light *= 1.22
                i = 4*(py*size+px)
                canvas.data[i:i+4] = bytes((clamp(100*light),clamp(138*light),clamp(78*light),255))
    canvas.bleed()
    write(target,canvas.data,size,size,alpha=True,scale=(512,512))


def palmate(target):
    """A fan-palm leaf laid out like pinnate(): stalk below, blades above."""
    rng = Random(83)
    width,height = 896,1792
    canvas = Canvas(width,height)
    heart = (width/2,height*0.36)
    canvas.strip([(width/2,height-4),(width/2,height*0.7),heart],(9,9,8),(134,140,80),(94,104,54))
    count = 46
    for i in range(count):
        a = -2.45+4.90*i/(count-1)
        # Blades stay inside the card: the facets meet at its edges.
        room = min(width*0.485/max(0.02,abs(sin(a))),height*0.345/max(0.02,cos(a)) if cos(a) > 0 else 1e9)
        reach = min(room,height*(0.25+0.095*max(0,cos(a))))*rng.uniform(0.88,0.99)
        tone = rng.uniform(0.84,1.12)*(1.05 if i%2 else 0.90)
        points = curve(heart,-pi/2+a,reach,rng.uniform(-0.07,0.07),12)
        w = height*0.0108
        canvas.strip(points,[w*k for k in (0.30,0.62,0.85,1,1,0.97,0.9,0.78,0.63,0.46,0.3,0.15,0.02)],
                     tuple(c*tone for c in (138,168,104)),tuple(c*tone*0.72 for c in (132,164,100)))
    canvas.bleed()
    write(target,canvas.data,width,height,alpha=True,scale=(512,1024))


def litter(target):
    """Fallen leaves, thick in the middle and scattered at the margin."""
    rng = Random(97)
    size = 1024
    canvas = Canvas(size,size)
    colors = ((150,122,62),(126,98,50),(168,140,76),(104,92,48),(116,118,58),(138,104,58))
    for _ in range(1150):
        a,r = rng.uniform(0,2*pi),0.42*rng.random()**0.85
        r *= 1+0.13*sin(3*a+1)+0.09*sin(5*a)
        x,y = size*(0.5+r*cos(a)),size*(0.5+r*sin(a))
        length = size*rng.uniform(0.030,0.052)
        leaf = curve((x,y),rng.uniform(0,2*pi),length,rng.uniform(-0.8,0.8),6)
        w,tone,color = length*rng.uniform(0.17,0.25),rng.uniform(0.66,1.14),rng.choice(colors)
        if all(3 < q < size-3 for p in leaf for q in p):
            canvas.strip(leaf,[w*q for q in (0.2,0.8,1,0.92,0.66,0.32,0.03)],
                         tuple(c*tone for c in color),tuple(c*tone*0.70 for c in color))
    canvas.bleed()
    write(target,canvas.data,size,size,alpha=True)


def beard(target):
    """Dark moss trailing from a wet beam; attached along the top edge."""
    rng = Random(103)
    size = 1024
    canvas = Canvas(size,size)
    for i in range(210):
        x = size*(0.05+0.90*rng.random())
        swell = 0.35+0.65*abs(sin(x/size*7.3+0.6))
        length = size*rng.uniform(0.16,0.92)*swell*(1-0.5*abs(2*x/size-1)**3)
        strand = curve((x,-4),pi/2+rng.uniform(-0.12,0.12),length,rng.uniform(-0.22,0.22),12)
        w,tone = size*rng.uniform(0.004,0.0105),rng.uniform(0.55,1.12)
        canvas.strip(strand,[w*(1-(k/12)**2.2)+0.5 for k in range(13)],
                     tuple(c*tone for c in (88,104,56)),tuple(c*tone*0.68 for c in (80,94,50)))
        for k in range(2,11,2):
            tuft = curve(strand[k],rng.uniform(0.4,2.7),size*rng.uniform(0.012,0.034),0.3,4)
            canvas.strip(tuft,[w*q for q in (0.6,0.7,0.5,0.3,0.05)],
                         tuple(c*tone for c in (98,118,60)),tuple(c*tone*0.7 for c in (80,96,50)))
    canvas.bleed()
    write(target,canvas.data,size,size,alpha=True,scale=(512,512))


def lime(masters, target):
    """The mineral crust left by a changing waterline, ragged along its top."""
    width,height = 1024,256
    sample = pcell(masters,"parity_stone",0,0)
    ragged,grain,fine = fractal(9,611,5),fractal(28,640,3),fractal(120,655,2)
    image = bytearray(4*width*height)
    for y in range(height):
        for x in range(width):
            p = (y*4)*SIZE+x
            # The edge samples only one row, so it is a line and not a cloud.
            edge = 36+92*ragged[SIZE*300+x]+32*(grain[SIZE*170+x]-0.5)
            depth = (y-edge)/56+(grain[p]-0.5)*1.1+(fine[p]-0.5)*1.5+0.28
            i = 3*((y*2%CELL)*CELL+min(x%1024,1023-x%1024)*2%CELL)
            gray = (0.3*sample[i]+0.59*sample[i+1]+0.11*sample[i+2])/131
            tone = (0.76+0.36*grain[p]+0.16*(fine[p]-0.5))*(0.70+0.30*gray)
            # Muted weathered gray-sage mineral crust over a dark olive drowned algae foot.
            foot = min(1,max(0,(y-170+22*(ragged[p]-0.5))/48))
            tracing = exp(-((y-edge-18-10*grain[p])/16)**2)
            tone *= 0.88+0.14*tracing+0.08*min(1,max(0,depth)/0.8)
            q = 4*(y*width+x)
            image[q:q+4] = bytes((clamp(158*tone*(1-0.54*foot)),clamp(170*tone*(1-0.44*foot)),
                                  clamp(150*tone*(1-0.60*foot)),255 if depth > 0 else 0))
    write(target,image,width,height,alpha=True)


def fieldstone(masters, target):
    """Rubble core where dressed facing fell away: two patches side by side.

    Whole stones make the outline, so no edge is ever cut straight. They sit
    in the wall's own texel density, under the shadow of the facing that is
    left, and moss creeps back over the break.
    """
    patch,columns,rows = 512,7,9
    samples = [pcell(masters,"parity_stone",1,1),pcell(masters,"parity_stone",0,0),cell(masters,"water",0,1)]
    moss = pcell(masters,"parity_stone",1,0)
    levels = []
    for sample in samples:
        picks = range(0,3*CELL*CELL,3*977)
        levels.append(sum(0.3*sample[i]+0.59*sample[i+1]+0.11*sample[i+2] for i in picks)/len(picks))
    grain,rough,damp = fractal(20,701,5),fractal(90,720,3),fractal(9,733,4)
    image = bytearray(4*2*patch*patch)
    for half in range(2):
        rng = Random(131+17*half)
        seeds,grid = [],{}
        for r in range(-1,rows+1):
            for c in range(-1,columns+1):
                x,y = (c+0.5*(r%2)+rng.uniform(-0.26,0.26)+0.25)/columns,(r+0.5+rng.uniform(-0.24,0.24))/rows
                # A lopsided blob; the margin loses and keeps single stones.
                a = atan2(y-0.5,x-0.5)
                reach = 0.335+0.050*sin(2*a+1.1+2*half)+0.040*sin(3*a+0.4+3*half)+rng.uniform(-0.035,0.035)
                kept = hypot(x-0.5,y-0.5) < reach
                pick = rng.choices((0,1,2),(0.30,0.44,0.26))[0]
                grid.setdefault((c,r),[]).append(len(seeds))
                seeds.append((x,y,kept,pick,rng.uniform(0.74,1.12),rng.randrange(CELL-150),rng.randrange(CELL-150),
                              rng.choice(((1.02,1.0,0.91),(0.99,1.0,0.94),(1.04,0.99,0.88),(0.96,1.0,0.95))),
                              rng.uniform(0.90,1.12)))
        count = patch*patch
        relief,edge,owner = array("f",bytes(4*count)),array("f",bytes(4*count)),array("i",bytes(4*count))
        for py in range(patch):
            for px in range(patch):
                n = (py*2)*SIZE+px*2
                u = (px+0.5)/patch+(grain[n]-0.5)*0.030
                v = (py+0.5)/patch+(grain[(px*2)*SIZE+py*2]-0.5)*0.024
                gx,gy = int(u*columns),int(v*rows)
                first = second = kept = lost = 9.0
                chosen = 0
                for gj in range(gy-2,gy+3):
                    for gi in range(gx-2,gx+3):
                        for k in grid.get((gi,gj),()):
                            seed = seeds[k]
                            d = hypot((u-seed[0])*columns*0.92/seed[8],(v-seed[1])*rows*0.92*seed[8])
                            if d < first:
                                first,second,chosen = d,first,k
                            elif d < second:
                                second = d
                            if seed[2]:
                                kept = min(kept,d)
                            else:
                                lost = min(lost,d)
                p = py*patch+px
                relief[p] = (min(1,(second-first)/0.50)**0.55)*(1-0.24*first*first)
                edge[p],owner[p] = lost-kept,chosen
        for y in range(patch):
            for x in range(patch):
                p,n = y*patch+x,(y*2)*SIZE+x*2
                e = edge[p]+(rough[n]-0.5)*0.12
                creep = damp[(n+half*SIZE*307)%(SIZE*SIZE)]-0.545+(rough[n]-0.5)*0.24+(0.05 if y > patch/2 else -0.02)
                green = creep-abs(e)*0.17 if e > -0.8 else -1
                if e < -0.05-0.24*grain[(n+SIZE*211)%(SIZE*SIZE)] and green <= 0:
                    continue
                q = 4*(y*2*patch+half*patch+x)
                light = 0.92+0.22*grain[n]
                if e < 0:                       # the broken thickness of the facing
                    k = 3*((60+y)*CELL+40+x)
                    r,g,b = samples[0][k],samples[0][k+1],samples[0][k+2]
                    under = y > 8 and edge[p-9*patch] > 0      # a lit lower lip
                    light *= (0.66 if under else 0.36)*(0.75+0.5*rough[n])*112/levels[0]
                    r,g,b = r*light,g*light,b*light*0.96
                else:
                    _,_,_,pick,tone,ox,oy,tint,_ = seeds[owner[p]]
                    sample = samples[pick]
                    k = 3*((oy+y%150)*CELL+ox+x%150)
                    r,g,b = sample[k],sample[k+1],sample[k+2]
                    gray = 0.3*r+0.59*g+0.11*b
                    h = relief[p]
                    slope = ((relief[min(patch-1,y+2)*patch+x]-relief[max(0,y-2)*patch+x])*1.7
                             +(relief[y*patch+min(patch-1,x+2)]-relief[y*patch+max(0,x-2)])*0.7)
                    light *= tone*88/levels[pick]*(1+max(-0.5,min(0.35,slope)))
                    light *= 0.30+0.70*min(1,h/0.42)
                    for k in range(2,27,3):     # shadow of the facing above
                        if y < k or edge[p-k*patch-min(x,k//3)] < 0:
                            light *= 0.50+0.50*k/27
                            break
                    light *= 0.70+0.30*min(1,e/0.30)
                    r,g,b = ((gray+(c-gray)*(0.24 if pick==1 else 0.44))*light*t for c,t in zip((r,g,b),tint))
                if green > 0:
                    cover = min(0.94,green*9+0.25) if e > 0 else 0.97
                    k = 3*((y%CELL)*CELL+(x+half*90)%CELL)
                    mr,mg,mb = moss[k],moss[k+1],moss[k+2]
                    gray = 0.3*mr+0.59*mg+0.11*mb
                    lift = 0.62+0.38*min(1,green*7)
                    r += ((gray+(mr-gray)*0.70)*lift*0.94-r)*cover
                    g += ((gray+(mg-gray)*0.70)*lift-g)*cover
                    b += ((gray+(mb-gray)*0.70)*lift+4-b)*cover
                image[q:q+4] = bytes((clamp(r),clamp(g),clamp(b),255))
    write(target,image,2*patch,patch,alpha=True)


def jobs(masters, output):
    """Name -> callable arguments for every composited surface."""
    from maps.awoken import glyphs            # it paints with this module
    result = {"aw_"+finish:(masonry,(masters,output/f"aw_{finish}.png",finish)) for finish in FINISH}
    result.update({
        "aw_stone_plain":(plain,(masters,output/"aw_stone_plain.png","trim")),
        "aw_stone_worn":(plain,(masters,output/"aw_stone_worn.png","worn")),
        "aw_stone_mossy":(plain,(masters,output/"aw_stone_mossy.png","mossy")),
        "aw_bark":(fibrous,(masters,output/"aw_bark.png","bark")),
        "aw_plank":(fibrous,(masters,output/"aw_plank.png","plank")),
        "aw_clay":(fibrous,(masters,output/"aw_clay.png","clay")),
        "aw_pad":(glow,(masters,output/"aw_pad.png",output/"aw_pad_luma.png","pad")),
        "aw_light":(glow,(masters,output/"aw_light.png",output/"aw_light_luma.png","light")),
        "aw_glyph":(glow,(masters,output/"aw_glyph.png",output/"aw_glyph_luma.png","glyph")),
        "aw_rift":(rift,(output/"aw_rift.png",)),
        "aw_palm":(pinnate,(output/"aw_palm.png",)),
        "aw_fan":(palmate,(output/"aw_fan.png",)),
        "aw_leaf":(broadleaf,(output/"aw_leaf.png",)),
        "aw_litter":(litter,(output/"aw_litter.png",)),
        "aw_beard":(beard,(output/"aw_beard.png",)),
        "aw_lime":(lime,(masters,output/"aw_lime.png")),
        "aw_rubble":(fieldstone,(masters,output/"aw_rubble.png")),
        "aw_water":(canal_water,(masters,output/"aw_water.png")),
        "aw_canopy":(foliage,(output/"aw_canopy.png","canopy")),
        "aw_grass":(tuft,(output/"aw_grass.png",)),
        "aw_mist":(haze,(output/"aw_mist.png",)),
        "aw_reed":(reed,(output/"aw_reed.png",)),
        **glyphs.jobs(masters,output),
    })
    return result


LUMAS = ("aw_pad_luma","aw_light_luma","aw_glyph_luma","aw_seal_luma")


def compose(masters, output):
    """Bake every surface in parallel. Output is deterministic."""
    from concurrent.futures import ProcessPoolExecutor
    work = jobs(masters,output)
    with ProcessPoolExecutor(max_workers=6) as pool:
        for job in [pool.submit(function,*arguments) for function,arguments in work.values()]:
            job.result()
    names = [*work,*LUMAS]
    for name in names:
        header = (output/(name+".png")).read_bytes()[:24]
        if header[:4]!=b"\x89PNG" or 0 in struct.unpack(">II",header[16:]):
            raise ValueError(f"Failed to compose {name}")
    return names
