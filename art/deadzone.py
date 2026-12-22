"""Zona Morta: assets in metres, Y up in Three and Z up in Blender."""
import bpy
import bmesh
import json
import math
from mathutils import Vector, Matrix
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
library = bpy.context.scene
library.name = "Oficina"
colors = {}


def material(hexcode):
    if hexcode not in colors:
        mat = bpy.data.materials.new(hexcode)
        mat.diffuse_color = [((int(hexcode[i:i+2],16)/255+.055)/1.055)**2.4
                             for i in (0,2,4)] + [1]
        colors[hexcode] = mat
    return colors[hexcode]


def solid(name, bm, coll, color):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.materials.append(material(color))
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    return obj


def block(bm, center, size):
    matrix = Matrix.Translation(center) @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1, matrix=matrix)



from math import sin, cos, pi, tau
import base64
import struct
import random

# Draft in game coordinates in metres, with +depth towards the viewer.
def v(p):
    return Vector((p[0], -p[2], p[1]))


modules = {}
iron, zinc, black, red = "41484a", "a5a99d", "191d20", "ae3926"
ivory, brass, paint, amber = "ebe1bd", "c59454", "697b78", "ffa442"


def start(name, position):
    global kit
    kit = bpy.data.collections.new(name)
    modules[name] = kit
    instance(library, name, *position, 0)


def instance(scene, name, x, y, z, yaw, scale=1):
    ob = bpy.data.objects.new(name, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = modules[name]
    ob.location = v((x,y,z))
    ob.rotation_euler.z = yaw
    ob.scale = (scale,)*3
    ob.empty_display_size = .1
    scene.collection.objects.link(ob)
    return ob


def box(name, p, size, color, bevel=0, tilt=0):
    bm = bmesh.new()
    block(bm, (0,0,0), (size[0],size[2],size[1]))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    ob = solid(name,bm,kit,color)
    ob.location = v(p)
    ob.rotation_euler.y = -tilt
    return ob


def skin(name, rings, color, cap=True, closed=False):
    bm = bmesh.new()
    rows = [[bm.verts.new(v(p)) for p in row] for row in rings]
    if cap:
        bm.faces.new(rows[0][::-1])
        bm.faces.new(rows[-1])
    for a,b in zip(rows,rows[1:]+(rows[:1] if closed else [])):
        for i in range(len(a)):
            bm.faces.new([a[i-1],a[i],b[i],b[i-1]])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return solid(name,bm,kit,color)


def tube(name, points, radius, color, sides=6, closed=False):
    points = list(map(Vector,points))
    prev = None
    rings = []
    for i, p in enumerate(points):
        a = points[i-1] if i or closed else p
        b = points[(i+1)%len(points)] if closed or i+1<len(points) else p
        t = (b-a).normalized()
        if prev is None:
            prev = Vector((0,0,1) if abs(t.z)<.9 else (1,0,0))
        u = (prev-t*prev.dot(t)).normalized()
        w = t.cross(u)
        prev = u
        r = radius[i] if isinstance(radius,list) else radius
        rings.append([p+r*(cos(j*tau/sides)*u+sin(j*tau/sides)*w) for j in range(sides)])
    return skin(name,rings,color,not closed,closed)


def rod(a,b,r,c,s=6):
    return tube("Perfil", [a,b], r,c,s)


def ring(x,y,z,r,g,c,n=20):
    tube("Aro",[(x+r*cos(i*tau/n),y+r*sin(i*tau/n),z) for i in range(n)],g,c,5,True)


def disc(x,y,z,r,d,c,n=16):
    rod((x,y,z-d/2),(x,y,z+d/2),r,c,n)



navy, blue, light, stone = "192444","2157be","8acce6","a9bad1"
gold, sun, cream, ruby = "e99b31","ffda75","fff1cc","d83c38"
teal, coal, dark = "57ebf8","292037","464468"


def lathe(name, profile, color, n=12, x=0, z=0):
    return skin(name,[[(x+r*sin(a*tau/n),h,z+r*cos(a*tau/n)) for a in range(n)] for h,r in profile],color)


def plate(name, points, z, thickness, color):
    return skin(name,[[(x,y,d) for x,y in points] for d in (z-thickness/2,z+thickness/2)],color)


def radial(name, count, r, y, width, height, depth, color):
    for j in range(count):
        a = j*tau/count
        ob = box(name,(r*sin(a),y,r*cos(a)),(width,height,depth),color)
        ob.rotation_euler.z = a



ash, rust, soot, flake, cement, army = "514942","86462b","28272a","b6814c","998e77","58654d"
start("sucata",(-4,0,-.5))
# Wheelbase and sill align with the original 2.0 by 4.2 m road obstacle.
box("Chassi",(0,.372,0),(1.67,.247,3.98),black,.086)
box("Carroceria",(0,.703,0),(1.904,.46,4.053),ash,.111)
box("Interior",(0,.86,-.132),(1.58,.27,2.53),black,.065)
box("Teto amassado",(-.05,1.384,-.288),(1.575,.094,1.74),soot,.041,-.034)
for s in (-1,1):
    for z in (-1.307,1.307):
        rod((s*.692,.322,z),(s*.999,.322,z),.327,black,12)
        rod((s*.975,.322,z),(s*1.004,.322,z),.212,ash,10)
        rod((s*.997,.322,z),(s*1.017,.322,z),.107,iron,7)
        for k in range(5):
            a=tau*k/5
            rod((s*1.003,.322+.152*sin(a),z+.152*cos(a)),
                (s*1.012,.322+.152*sin(a),z+.152*cos(a)),.036,black,5)
    for z,top in [(-1.54,-1.073),(-.29,-.33),(1.156,.521)]:
        rod((s*.855,.913,z),(s*.727-.047,1.39,top),.058,ash,5)
    box("Soleira",(s*.96,.404,0),(.074,.109,1.86),rust,.024)
    box("Porta",(s*.953,.687,-.055),(.047,.48,1.732),soot,.019)
    for z in (-.719,.206):
        box("Maçaneta",(s*.988,.831,z),(.032,.041,.165),paint)
    box("Encosto",(s*.372,1.052,-.148),(.544,.443,.186),ash,.038).rotation_euler.x=.144
    box("Farol quebrado",(s*.659,.733,2.013),(.438,.183,.065),black,.025)
    box("Lanterna",(s*.642,.711,-2.025),(.41,.173,.049),"692c21",.019)
box("Grade",(0,.668,2.022),(.76,.23,.038),black)
for i in range(4):
    box("Aleta",(0,.589+.053*i,2.048),(.72,.019,.021),iron)
box("Para-choque",(0,.463,2.031),(1.898,.112,.115),iron,.034,.036)
box("Motor queimado",(0,.927,1.553),(1.29,.115,.729),soot,.04)
for i in range(6):
    box("Cilindro",(-.311+i*.124,1,.0+1.53),(.087,.088,.45),ash)
for i in range(3):
    x=-.36+i*.131
    tube("Mangueira",[(x,.947,1.25),(x,1.09,1.532),(x-.174,.989,1.783)],.031,rust,5)
box("Placa",(0,.463,-2.02),(.43,.153,.044),cement)
box("Friso",(0,.932,-1.737),(1.703,.045,.373),ash,.019)
for j in range(3):
    box("Chapa",(-.42+j*.44,1.44,-.299),(.047,.021,1.41),iron)
ring(-.388,1.109,.48,.153,.021,black,10)

start("bloqueio",(0,0,-1.9))
def rect(y,w,d):
    return [(x*w,y,z*d) for x,z in [(-1,-1),(-1,1),(1,1),(1,-1)]]
skin("Barreira Jersey",[rect(.002,1.746,.295),rect(.182,1.746,.295),
     rect(.496,1.736,.14),rect(.934,1.73,.108),rect(.991,1.67,.076)],cement)
for side in (-1,1):
    box("Tinta gasta",(0,.714,side*.144),(3.35,.367,.027),soot)
    for i in range(11):
        box("Faixa",(-1.478+i*.291,.711,side*.162),(.144,.386,.014),
            "df9f34" if i not in (3,9) else flake,0,.367)
    for x in (-1.112,1.112):
        box("Vão",(x,.078,side*.296),(.319,.142,.012),black)
for x in (-1.182,1.182):
    tube("Olhal",[(x-.082,.963,0),(x-.057,1.066,0),(x+.058,1.066,0),(x+.082,.963,0)],.023,rust,5)

start("bomba",(2.64,0,-1.9))
box("Sapata",(0,.064,0),(.8,.128,.5),iron,.033)
box("Gabinete",(0,.58,0),(.719,1.024,.451),"8f3224",.044)
box("Mostrador",(0,1.204,0),(.786,.599,.492),cement,.057)
for s in (-1,1):
    box("Visor",(0,1.266,s*.244),(.636,.283,.034),black,.014)
    for j in range(6):
        x=-.247+.098*j
        box("Rolo",(x,1.277,s*.266),(.071,.128,.011),ivory if j<4 else red)
        for h in (-.03,.014):
            box("Dígito",(x,1.27+h,s*.274),(.05,.016,.008),soot)
    box("Placa",(0,.608,s*.226),(.327,.327,.038),brass,.014,.785)
tube("Mangueira",[(.37,1.29,0),(.465,1.13,.051),(.484,.355,.108),(.33,.171,.25),
     (.148,.18,.283),(.058,.363,.235),(.247,.87,.266)],.026,black,6)
rod((.241,.801,.251),(.301,1.037,.244),.05,iron)

start("gerador",(0,0,.19))
box("Base",(0,.074,0),(1.19,.14,.793),iron,.032)
box("Tanque",(0,.679,0),(1.06,.192,.61),"b56426",.045)
box("Motor",(0,.364,0),(.95,.41,.522),army,.039)
for x in (-.548,.548):
    tube("Gaiola",[(x,.117,-.356),(x,.751,-.356),(x,.804,-.274),(x,.804,.273),(x,.743,.356),(x,.117,.356)],.038,iron)
for z in (-.357,.357):
    rod((-.556,.577,z),(.556,.577,z),.024,black)
rod((.32,.77,0),(.32,.841,0),.083,black,8)
disc(-.217,.369,.281,.2,.096,black)
ring(-.217,.369,.346,.172,.022,paint,14)
disc(-.217,.369,.343,.06,.037,zinc,8)
for i in range(6):
    a=tau*i/6
    rod((-.217,.37,.355),(-.217+.159*cos(a),.37+.159*sin(a),.355),.013,paint,4)
box("Comando",(.217,.363,.277),(.344,.305,.068),iron)
disc(.158,.373,.324,.072,.044,ivory,10)
for i in range(3):
    box("Chave",(.308,.281+i*.079,.324),(.061,.052,.032),red if i==2 else black)
tube("Escape",[(-.471,.44,-.163),(-.547,.574,-.16),(-.453,.818,-.15),(-.453,1.211,-.15)],.044,soot)
rod((-.453,1.193,-.15),(-.453,1.243,-.15),.073,iron)

start("radar",(2.35,0,.16))
# Origin on the azimuth bearing. The game can pivot the entire dish.
box("Pedestal",(0,.109,0),(.761,.218,.726),army,.063)
rod((0,.14,0),(0,.966,0),.131,iron,10)
for s in (-1,1):
    rod((s*.301,.117,0),(s*.491,1.017,0),.059,paint)
    rod((s*.46,.945,0),(s*.141,.945,0),.06,iron)
def dish(r,d):
    return [(r*cos(a*tau/16),1.21+r*sin(a*tau/16),d) for a in range(16)]
skin("Refletor",[dish(.103,-.169),dish(.674,.071),dish(1.078,.377),
     dish(1.078,.426),dish(.674,.138),dish(.103,-.101)],"adb7aa")
ring(0,1.21,.414,1.078,.04,iron,16)
for i in range(8):
    a=tau*i/8
    tube("Costela",[(0,1.21,-.188),(.665*cos(a),1.21+.665*sin(a),.05),
         (1.076*cos(a),1.21+1.076*sin(a),.38)],.026,iron,4)
    if i%2==0:
        rod((1.07*cos(a),1.21+1.07*sin(a),.41),(0,1.21,1.019),.022,iron,5)
disc(0,1.21,1.035,.123,.259,red,8)

start("filtro",(1.53,1,1.92))
box("Respirador",(0,0,.017),(.239,.143,.128),army,.041)
for s in (-1,1):
    disc(.096*s,-.017,.079,.061,.105,iron,8)
    disc(.096*s,-.017,.14,.054,.025,brass,8)
    disc(.096*s,-.017,.156,.037,.012,black,8)
box("Respiro",(0,.013,.087),(.082,.094,.049),black,.017)
for i in range(3):
    box("Ranhura",(0,-.011+i*.024,.115),(.062,.009,.015),zinc)

display = bpy.data.scenes.new("Ponto de controle")
display.frame_start=1
display.frame_end=121
display.render.fps=24
instance(display,"sucata",-2.18,0,2.46,.34)
instance(display,"bloqueio",1.06,0,1.92,-.084)
instance(display,"gerador",2.28,0,-.25,.31)
station = instance(display,"radar",2.28,2.7,-1.75,0)
for f in range(1,122,5):
    station.rotation_euler.z = tau*(f-1)/120
    station.keyframe_insert(data_path="rotation_euler",frame=f)
for i in (-1,0,1):
    instance(display,"bomba",i*3.5,0,-5.1,0)
deck = bmesh.new()
block(deck,(0,0,-.105),(12,14,.207))
block(deck,(2.28,1.75,1.35),(1.04,1.04,2.7))
solid("Pátio",deck,display.collection,ash)
bpy.context.view_layer.update()
# Export one material per triangle.
import zlib


def export_module(collection):
    verts, tris, palette = [], [], []
    deps = bpy.context.evaluated_depsgraph_get()
    for original in collection.objects:
        obj = original.evaluated_get(deps)
        mesh = obj.to_mesh()
        mesh.calc_loop_triangles()
        offset = len(verts)
        for vertex in mesh.vertices:
            p = (obj.matrix_world @ vertex.co) - collection.instance_offset
            verts.append(tuple(round(1000*k) for k in (p.x,p.z,-p.y)))
        for tri in mesh.loop_triangles:
            code = mesh.materials[tri.material_index].name
            if len(code) != 6 or any(c not in '0123456789abcdefABCDEF' for c in code):
                raise ValueError("Use material names in RRGGBB: " + code)
            if code not in palette:
                palette.append(code)
            tris.append((*[offset+j for j in tri.vertices],palette.index(code)))
        obj.to_mesh_clear()
    assert 0<len(tris)<5000
    blob = struct.pack("<HHB",len(verts),len(tris),len(palette))
    blob += bytes.fromhex("".join(palette))
    blob += b"".join(struct.pack("<hhh",*p) for p in verts)
    blob += b"".join(struct.pack("<HHHB",*tri) for tri in tris)
    print("MESH",collection.name,len(verts),len(tris),len(blob))
    return base64.b64encode(zlib.compress(blob,9)).decode("ascii")


def write_meshes(modules):
    bpy.context.view_layer.update()
    packed = {name:export_module(kit) for name,kit in modules.items()}
    source = "// Generated by art/deadzone.py.\nexport default " + json.dumps(packed,indent=2) + ";\n"
    Path("js/salvageData.js").write_text(source,encoding="utf8")



write_meshes(modules)

# Expose the source meshes directly in the workshop. The instance offset
# cancels the display translation in the checkpoint scene.
for preview in list(library.objects):
    collection = preview.instance_collection
    shift = preview.location.copy()
    collection.instance_offset = shift
    for obj in collection.objects:
        obj.location += shift
    library.collection.children.link(collection)
    bpy.data.objects.remove(preview, do_unlink=True)


for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
            space.region_3d.view_distance = 10
bpy.ops.wm.save_as_mainfile(filepath=str(Path("Deadzone.blend").resolve()), compress=True)
