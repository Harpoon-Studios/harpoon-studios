"""Run with Blender --background --python island.py."""
import bpy
from math import sin, cos, pi
from mathutils import Vector, Euler
from random import Random
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
rng = Random(47)
V = Vector
tau = 2*pi
parts = {}

def face(color, *points):
    vertices, faces = parts.setdefault(color, ([], []))
    faces.append(tuple(range(len(vertices), len(vertices)+len(points))))
    vertices.extend(points)

def box(color, center, size, tilt=0):
    rotation = Euler((0,tilt,0)).to_matrix()
    corners = [V(center)+rotation@V((x*size[0]/2,y*size[1]/2,z*size[2]/2))
               for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    for indices in ((0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)):
        face(color, *(corners[i] for i in indices))

def ring(center,radius,count=9):
    return [V(center)+V((radius*cos(tau*i/count),radius*sin(tau*i/count),0)) for i in range(count)]

def join(lower,upper,color):
    for i in range(len(lower)):
        face(color,lower[i-1],lower[i],upper[i],upper[i-1])

def pole(color,x,y,base,top,radius):
    lower = ring((x,y,base),radius)
    upper = ring((x,y,top),radius)
    join(lower,upper,color)
    face(color,*upper)
    face(color,*reversed(lower))

def rock(color,center,size):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1)
    obj = bpy.context.object
    points = [V(center)+V([a*b for a,b in zip(v.co,size)]) for v in obj.data.vertices]
    for polygon in obj.data.polygons:
        face(color,*(points[i] for i in polygon.vertices))
    bpy.data.objects.remove(obj,do_unlink=True)

# Match the water shader's irregular ellipse.
previous = None
for radius,height,color in [(1.12,-.38,'c69158'),(1,0,'dab57b'),(.91,.24,'f4d799'),
                            (.76,.44,'ffe4ab'),(.58,.50,'ffe4ab'),(.3,.52,'ffe4ab')]:
    edge = []
    for i in range(96):
        a = tau*i/96
        r = radius*(1+.075*sin(3*a+.6)+.045*cos(5*a-.4))
        edge.append(V((5.5*r*cos(a),4.15*r*sin(a),height+.014*sin(13*a))))
    if previous:
        join(previous,edge,color)
    previous = edge
for i in range(96):
    face('ffe4ab',edge[i-1],edge[i],(0,0,.53))

def palm(x,y,h,lean):
    base = V((x,y,.32))
    for i in range(15):
        t = i/14
        tip = base+V((lean*t*t,.3*sin(t*3),h*t))
        current = ring(tip,.115+.085*(1-t)**3+.014*(i%2))
        if i:
            join(last,current,('92532e','b97842','a86636')[i%3])
        last = current
    for i in range(5):
        a = i*tau/5
        rock('663821',tip+V((.16*cos(a),.16*sin(a),-.12)),(.14,.14,.18))
    for i in range(14):
        a = i*2.4
        direction = V((cos(a),sin(a),0))
        side = V((-sin(a),cos(a),0))
        length = rng.uniform(1.35,1.95)
        rise = .72+.08*i
        drop = 1.52 if i<8 else .98
        shade = rng.choice(['237746','328d49','56ad48','9acb49'])
        def spine(t):
            return tip+direction*(length*t)+V((0,0,rise*t-drop*t*t))
        for j in range(10):
            t = j/10
            start,end = spine(t),spine(t+.1)
            width = .32*sin(pi*(t+.05))**.65
            for sign in (-1,1):
                outer = side*(sign*width)-V((0,0,width*.55))
                face(shade,start,end,spine(t+.16)+outer*.67,spine(t+.075)+outer)
                face(shade,start,spine(t+.075)+outer,spine(t+.025)+outer*.85)

for args in [(-3.1,.6,3.6,-.8),(-1.7,2.3,4.5,-.5),(-2.45,-1.65,2.65,-.55),
             (.1,2.65,3.55,.35),(3.25,1.1,3.25,.75)]:
    palm(*args)

wood = ['a75b35','bd7644','cf8b52','da9960']
dark = '593822'
# Dock and porch
for i in range(32):
    y = 1.36-i*.235
    box(rng.choice(wood),(1.25,y,.81),(3.2 if i<14 else 1.42,.224,.12))
for y in [-1.98,-3.35,-4.7,-5.84]:
    for x in [.61,1.89]:
        pole(dark,x,y,-.65,1.18,.088)
        pole('e6c48c',x,y,1.01,1.09,.093)
    box(dark,(1.25,y,.67),(1.56,.15,.16))
for x in [-.2,2.7]:
    for y in [-1.65,1.25]:
        pole(dark,x,y,.2,2.8,.1)
# Board walls, door, shutters and window
for i in range(13):
    x = .05+i*.2
    for y in [-.94,1.13]:
        box(rng.choice(wood),(x,y,1.74),(.194,.1,1.74))
    for x in [-.04,2.54]:
        box(rng.choice(wood),(x,.09+(i-6)*.16,1.74),(.1,.155,1.74))
for x in [-.04,2.54]:
    for y in [-.94,1.13]:
        box(dark,(x,y,1.75),(.15,.15,1.85))
box('22404a',(.78,-1.02,1.64),(.78,.08,1.54))
box('f8d698',(.78,-1.08,2.43),(.94,.12,.11))
pole('ffbf44',1.02,-1.11,1.54,1.64,.055)
for x,y,side in [(1.93,-1.04,False),(2.64,.1,True)]:
    def trim(color,u,z,w,h):
        offset = {'174052':.012,'f7dfb5':.024 if w<.92 else 0}.get(color,.01)
        box(color,(x+offset if side else x+u,y+u if side else y-offset,z),(.1,w,h) if side else (w,.1,h))
    trim('f7dfb5',0,1.85,.92,.83)
    trim('174052',0,1.85,.75,.66)
    trim('f7dfb5',0,1.85,.05,.68)
    trim('f7dfb5',0,1.85,.76,.05)
    for u in [-.58,.58]:
        trim('238c88',u,1.85,.21,.78)
# Gabled roof with overlapping red boards
for sign in [-1,1]:
    for i in range(8):
        t = (i+.5)/8
        box(rng.choice(['a93222','d64c30','ee6940']),(1.25+sign*1.83*t,-.25,3.53-.94*t),
            (.27,3.48,.1),sign*.475)
    for y in [-.94,1.13]:
        for i in range(6):
            t = (i+.5)/6
            height = .83*(1-t)
            box('ad6338',(1.25+sign*t*1.32,y,2.6+height/2),(.22,.12,height))
    box(dark,(1.25+sign*1.82,-.25,2.55),(.12,3.55,.16))
box('ff9550',(1.25,-.25,3.54),(.19,3.56,.14))
# Life ring on porch
for i in range(24):
    a = i*tau/24
    box('fff4d9' if i%6<2 else 'fc4820',(-.2+.31*cos(a),-1.78,1.72+.31*sin(a)),(.095,.1,.105),-a)
for i in range(45):
    a = rng.random()*tau
    r = rng.uniform(.74,.93)
    x,y = 5.2*r*cos(a),3.9*r*sin(a)
    if abs(x-1.25)<1.2 and y<0:
        continue
    s = rng.uniform(.09,.35)
    rock(rng.choice(['877e70','ada28d','736b60']),(x,y,.23),(s,s*.85,s*1.1))
for x,y in [(-3,-1),(-2,1),(-1.6,2),(3,.8),(3.2,-.5),(-1,-1.75)]:
    for i in range(18):
        a = i*2.4
        start = V((x,y,.37))
        d = V((cos(a),sin(a),0))
        middle = start+.22*d+V((0,0,.23))
        face(rng.choice(['769e36','548b39','b3c844']),start,middle+.09*V((-sin(a),cos(a),0)),
             start+d*.48+V((0,0,rng.uniform(.26,.63))),middle-.09*V((-sin(a),cos(a),0)))

for color,(vertices,faces) in parts.items():
    mesh = bpy.data.meshes.new(color)
    mesh.from_pydata(vertices,[],faces)
    obj = bpy.data.objects.new(color,mesh)
    bpy.context.collection.objects.link(obj)
    material = bpy.data.materials.new(color)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = [ (n/255)**2.2 for n in bytes.fromhex(color) ]+[1]
    shader.inputs['Roughness'].default_value = 1
    mesh.materials.append(material)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_suffix('.blend')))
bpy.ops.export_scene.gltf(filepath=str(Path(__file__).with_suffix('.glb')),export_format='GLB')
