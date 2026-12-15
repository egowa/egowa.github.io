"""Quest 3 mini. Local X across the visor, Y toward the wearer, Z up.
Dimensions are proportions for the shelf display, not a mechanical drawing.
"""
from math import cos, sin, pi, tau, exp, radians
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from lib import box, cyl, sphere, tube, mesh_obj, toy, noisy, hexc

def loft(name, rows, mat, loop=False):
    """Connect a sequence of closed sections. A return path gives a hollow gasket."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in row] for row in rows]
    for low, high in zip(rings, rings[1:] + (rings[:1] if loop else [])):
        for i in range(len(low)):
            bm.faces.new((low[i-1], low[i], high[i], high[i-1]))
    if not loop:
        bm.faces.new(reversed(rings[0]))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = len(f.verts) == 4
    return mesh_obj('ns_vr_'+name, bm, [mat])

def visor_ring(width, height, y, curve, nose=0):
    def signed(t, power):
        return (1 if t >= 0 else -1) * abs(t)**power
    for i in range(56):
        a = tau*i/56
        u, v = signed(cos(a),.72), signed(sin(a),.8)
        x = width*u*(1-.029*v)
        z = height*v + (nose*exp(-(x/17)**2) if v < 0 else 0)
        yield (x, y+curve*(u*u+.31*v*v), z)

def oval(r, half, offset, horizontal=False):
    # Two real semicircles, with straight sides in between.
    for sign in (1,-1):
        for j in range(11):
            x = sign*r*cos(j*pi/10)
            z = sign*(half+r*sin(j*pi/10))
            yield (offset,z,x) if horizontal else (x,offset,z)

def ribbon(name, points, width, thickness, across, mat):
    path = list(map(Vector,points))
    rows = []
    for i, p in enumerate(path):
        along = (path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        n = along.cross(Vector(across)).normalized()
        axis = n.cross(along).normalized()
        a,b = width/2,thickness/2
        rows.append([p+axis*u+n*v for u,v in ((-a,0),(-a+b,-b),(a-b,-b),(a,0),(a-b,b),(-a+b,b))])
    return loft(name,rows,mat)

def headset(origin, scale=.00139, yaw=16, pitch=-9):
    scene = bpy.context.scene
    before = set(scene.objects)
    shell = toy('quest3_ceramic','#f3f4f5',rough=.39,coat=.12)
    pearl = toy('quest3_pearl','#d7d9e0',rough=.51)
    slit = toy('quest3_gap','#494956',rough=.74,coat=0)
    rubber = toy('quest3_seal','#252530',rough=.79,coat=0)
    cloth = noisy('quest3_knit',hexc('#dfdfe6'),rough=.84,scale=102,amt=.17,bump=.045)
    foam = noisy('quest3_foam',hexc('#393741'),rough=.9,scale=95,amt=.16,bump=.04)
    glass = toy('quest3_ink','#080a10',rough=.32,coat=.08)
    iris = toy('quest3_iris','#232b37',rough=.32,coat=.22)
    glint = toy('quest3_glint','#77899e',rough=.21)
    # Convex face, thin recessed seam, a wraparound frame and a scooped nose bridge.
    loft('shield',[visor_ring(87*r,45*r,9*r*r,6*r*r) for r in
                   (.10,.32,.56,.77,.90,.97,1)] + [visor_ring(87.6,45.5,10.6,6)],shell)
    loft('seam',[visor_ring(87.7,45.6,10.55,6),visor_ring(88.4,46.2,12.4,6)],slit)
    loft('housing',[visor_ring(*p) for p in ((88.4,46.2,12.4,6),(89,46.8,13.3,6),
         (91,48,18,5),(92,48.5,26,4,2),(91,48.2,39,3,7),(89,47,46,2,11),
         (85,45,49,1,14))],shell)
    loft('interface',[visor_ring(*p) for p in ((85,45,48,1,14),(88,47,52,1,16),
         (86,46,60,3,23),(83,45,64,4,28),(70,35,62,4,25),(70,35,49,1,18))],rubber,True)
    loft('cushion',[visor_ring(*p) for p in ((84,44,59,4,26),(86,46,63,4,30),
         (85,46,68,5,31),(80,42,72,6,31),(74,38,72,6,30),
         (70,34,67,5,26),(70,34,60,4,24))],foam,True)
    # Sensor windows are low on the front. The centre depth window has no camera pair.
    for i,x in enumerate((-37,0,37)):
        y = 15*(x/87)**2 + 1.4
        def capsule(name, profile, mat):
            ob=loft(name,[oval(r,8.4,d) for r,d in profile],mat)
            ob.location=(x,y,-19)
            ob.rotation_euler=(radians(11),0,radians(x*.26))
            return ob
        capsule('collar',[(8.9,3),(8.9,-1.5),(8.5,-2.4),(7.65,-2.66)],shell)
        lens=capsule('glass',[(7.65,-2.57),(7.52,-2.94),(7.24,-3.02)],glass)
        def spot(name,x0,z0,d,r,mat):
            pos = lens.location+lens.rotation_euler.to_matrix()@Vector((x0,-d,z0))
            o=sphere('ns_vr_'+name,r,pos,mat,seg=14,rings=6,scale=(1,.115,1))
            o.rotation_euler=lens.rotation_euler
        if i==1:
            spot('depth',0,8.4,3.06,1.05,iris)
        else:
            for z in (-7.8,7.8):
                spot('optic',0,z,3.08,4.98,iris)
                spot('pupil',0,z,3.59,3.04,glass)
                spot('reflection',-1,z+1.1,3.92,.89,glint)
    # Subtle raised loop on the white face.
    pts=[]
    for j in range(32):
        t=tau*j/32
        x=5.6*cos(t)
        z=33+3.0*sin(2*t)
        pts.append((x,15*(x/87)**2+10.86*(z/45)**2-.24,z))
    tube('ns_vr_mark',pts,.66,pearl,res=1,ring=4,closed=True)

    for s in (-1,1):
        # Padded lens rims, audio arms with rounded pivots, woven overlays.
        for radius,y,mat in ((28,53,rubber),(24,56,iris),(21,57,glass)):
            cyl('ns_vr_lens',radius,4,(s*35,y,3),mat,rot=(pi/2,0,0),verts=24,bevel=1)
        arm=loft('arm',[oval(r,28,s*x,True) for x,r in ((86,13),(89,15),(94,15),(96,13))],shell)
        arm.location=(0,62,6)
        arm.rotation_euler.x=radians(-9)
        facing=loft('arm_weave',[oval(r,27,s*x,True) for x,r in ((95,12),(97,12),(97.6,11))],cloth)
        facing.location=arm.location
        facing.rotation_euler.x=arm.rotation_euler.x
        for x,r,mat in ((97.6,4.8,pearl),(98.1,2.8,slit)):
            cyl('ns_vr_port',r,1,(s*x,36,10),mat,rot=(0,pi/2,0),verts=16,bevel=.32)
        # Side tracking lens low on the cheek.
        for d,r,mat in ((0,4.7,rubber),(1,3,iris)):
            ob=sphere('ns_vr_side_cam',r,(s*(86+d),31,-24),mat,seg=16,rings=8,scale=(.34,1,1))
            ob.rotation_euler.y=s*.51
        for level in (-1,1):
            path=[(s*94,78,3),(s*94,94,1),(s*90,116,1+level*10),
                  (s*80,135,5+level*18),(s*65,148,8+level*24),
                  (s*44,157,12+level*28),(s*23,161,14+level*30),(0,162,15+level*31)]
            ribbon('band',path,17,3.3,(0,0,1),cloth)
        box('ns_vr_slider',(10,5.7,22),(s*32,160,-15),shell,bevel=2,rot=(0,0,-s*.16))
    ribbon('crown',[(0,48,40),(0,57,53),(0,70,65),(0,84,74),(0,100,79),
                    (0,115,80),(0,130,77),(0,145,69),(0,157,58),(0,162,46),
                    (0,162,31),(0,162,-16)],31,3.5,(1,0,0),cloth)
    ribbon('fastener',[(0,76,71),(0,87,77.9),(0,100,82.4),(0,115,83.5),(0,130,80.5)],
           31.4,3,(1,0,0),pearl)
    objects=[o for o in scene.objects if o not in before]
    transform=Euler((radians(pitch),0,radians(yaw))).to_matrix().to_4x4() @ Matrix.Scale(scale,4)
    # Rest the headset on the shelf using its actual lowest vertex.
    base=min((transform @ o.matrix_basis @ v.co).z for o in objects if o.type=='MESH' for v in o.data.vertices)
    place=Matrix.Translation(Vector(origin)-Vector((0,0,base))) @ transform
    for o in objects: o.matrix_basis=place @ o.matrix_basis
