"""Render the decorative school inventory hero. Requires numpy, Pillow and scipy.

Run from the repository root: python frontend/scripts/render-school-hero.py
The generated PNG is a static frontend asset; rendering is not needed to run Vite.
"""
from pathlib import Path
import math
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1000, 700
meshes = []


def unit(v):
    return np.asarray(v, dtype=float) / np.linalg.norm(v)


def color(hexcode):
    return np.array([int(hexcode[i:i+2], 16) for i in (0, 2, 4)]) / 255


def rotate(points, angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.asarray(points) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def rounded_box(center, size, radius, tint, angle=0):
    half = np.array(size) / 2
    radius = min(radius, min(half) * .98)
    vertices, normals, triangles = [], [], []
    # Concentrate subdivisions on the rounded edges.
    def samples(h):
        return np.unique(np.r_[np.linspace(-h, -h+radius, 5), 0,
                               np.linspace(h-radius, h, 5)])
    for axis in range(3):
        a, b = [k for k in range(3) if k != axis]
        for sign in (-1, 1):
            us, vs = samples(half[a]), samples(half[b])
            start = len(vertices)
            for u in us:
                for v in vs:
                    p = np.zeros(3)
                    p[axis], p[a], p[b] = sign*half[axis], u, v
                    inner = np.clip(p, -half+radius, half-radius)
                    n = unit(p-inner)
                    vertices.append(rotate(inner+n*radius, angle)+center)
                    normals.append(rotate(n, angle))
            for i in range(len(us)-1):
                for j in range(len(vs)-1):
                    q = start+i*len(vs)+j
                    triangles.extend([(q, q+len(vs), q+1),
                                      (q+1, q+len(vs), q+len(vs)+1)])
    meshes.append((np.array(vertices), np.array(normals), triangles, color(tint)))


def tube(start, end, r1, r2, tint, sides=24):
    start, end = np.array(start), np.array(end)
    axis = unit(end-start)
    ref = [0, 0, 1] if abs(axis[2]) < .9 else [1, 0, 0]
    u = unit(np.cross(axis, ref))
    v = np.cross(axis, u)
    vertices, normals, tris = [], [], []
    for p, radius in ((start, r1), (end, r2)):
        for i in range(sides):
            t = 2*math.pi*i/sides
            n = u*math.cos(t)+v*math.sin(t)
            vertices.append(p+radius*n)
            normals.append(n)
    for i in range(sides):
        j = (i+1) % sides
        tris.extend([(i, j, i+sides), (j, j+sides, i+sides)])
    for p, radius, normal in ((start, r1, -axis), (end, r2, axis)):
        c = len(vertices)
        vertices.append(p); normals.append(normal)
        for i in range(sides):
            t = 2*math.pi*i/sides
            vertices.append(p+radius*(u*math.cos(t)+v*math.sin(t)))
            normals.append(normal)
        for i in range(sides):
            tris.append((c, c+1+i, c+1+(i+1)%sides))
    meshes.append((np.array(vertices), np.array(normals), tris, color(tint)))


def book(cx, cy, z, angle, cover):
    def part(local, size, radius, tint):
        p = rotate(local, angle) + [cx, cy, z]
        rounded_box(p, size, radius, tint, angle)
    part([0, 0, .035], [2.36, 1.62, .07], .035, cover)
    part([.035, .015, .205], [2.23, 1.51, .27], .045, 'f4e9d5')
    # Fine page edges along the exposed fore-edge.
    for h in (.115, .16, .21, .26, .30):
        part([.035, -.743, h], [2.12, .009, .008], .004, 'd7c6ac')
    part([0, 0, .375], [2.36, 1.62, .075], .035, cover)
    part([-1.13, 0, .205], [.12, 1.62, .39], .05, cover)
    # Embossed cover border.
    for x in (-.93, .93):
        part([x, 0, .416], [.015, 1.23, .009], .004, 'c9addf')
    for y in (-.615, .615):
        part([0, y, .416], [1.87, .015, .009], .004, 'c9addf')


def solid(vertices, faces, tint):
    points = np.array(vertices, dtype=float)
    center = points.mean(axis=0)
    vs, ns, ts = [], [], []
    for face in faces:
        polygon = points[list(face)]
        normal = unit(np.cross(polygon[1]-polygon[0], polygon[2]-polygon[0]))
        if np.dot(normal, polygon.mean(axis=0)-center) < 0:
            normal = -normal
        start = len(vs)
        vs.extend(polygon)
        ns.extend([normal]*len(polygon))
        ts.extend((start, start+i, start+i+1) for i in range(1, len(polygon)-1))
    meshes.append((np.array(vs), np.array(ns), ts, color(tint)))


def roof(x, y, width, depth, base, rise):
    a, b = width/2, depth/2
    vertices = [[x-a,y-b,base],[x+a,y-b,base],[x,y-b,base+rise],
                [x-a,y+b,base],[x+a,y+b,base],[x,y+b,base+rise]]
    solid(vertices, [(0,1,2),(3,4,5),(0,3,5,2),(1,4,5,2),(0,1,4,3)], 'c86d65')
    tube([x,y-b,base+rise],[x,y+b,base+rise],.035,.035,'e3947e')


def school_building():
    # A miniature school, with a plinth, two classroom wings and a clock tower.
    rounded_box([0,0,.08],[4.65,2.65,.16],.08,'73579e')
    rounded_box([0,0,.19],[4.42,2.44,.10],.05,'c9b9df')
    for x in (-1.36,1.36):
        rounded_box([x,0,.93],[1.55,1.70,1.38],.07,'e8bd86')
        rounded_box([x,0,1.59],[1.68,1.84,.12],.05,'e7d1ae')
        roof(x,0,1.72,1.91,1.64,.40)
        for wx in (x-.36,x+.36):
            rounded_box([wx,-.867,1.02],[.49,.09,.69],.04,'f6dfbb')
            rounded_box([wx,-.919,1.02],[.36,.035,.55],.025,'478995')
            rounded_box([wx,-.945,1.02],[.37,.025,.035],.012,'e5c89d')
            rounded_box([wx,-.945,1.02],[.025,.025,.55],.01,'e5c89d')
        # Side windows visible from the camera.
        if x > 0:
            for wy in (-.39,.39):
                rounded_box([x+.79,wy,1.02],[.08,.48,.66],.035,'f6dfbb')
                rounded_box([x+.836,wy,1.02],[.025,.35,.52],.012,'478995')
    rounded_box([0,0,1.19],[1.40,1.95,1.90],.07,'efd2a1')
    rounded_box([0,0,2.10],[1.56,2.06,.11],.04,'f5dfbd')
    roof(0,0,1.68,2.13,2.15,.56)
    # Entrance and steps.
    rounded_box([0,-.99,.73],[.65,.10,1.00],.06,'b28a67')
    rounded_box([0,-1.05,.70],[.49,.055,.87],.035,'745396')
    rounded_box([0,-1.09,.70],[.025,.025,.82],.01,'bfa4d7')
    for x in (-.10,.10):
        tube([x,-1.10,.66],[x,-1.14,.66],.035,.035,'efc16f')
    rounded_box([0,-1.13,.30],[.93,.40,.12],.05,'d4b9a0')
    # Clock face and hands on the upper facade.
    tube([0,-.98,1.73],[0,-1.06,1.73],.26,.26,'a87855',48)
    tube([0,-1.06,1.73],[0,-1.08,1.73],.22,.22,'fff0d7',48)
    tube([0,-1.10,1.73],[0,-1.10,1.88],.018,.018,'57416d')
    tube([0,-1.10,1.73],[.12,-1.10,1.69],.018,.018,'57416d')
    tube([0,-1.11,1.73],[0,-1.13,1.73],.035,.035,'d69a52')


def backpack():
    # Front faces negative Y, with notebooks tucked behind the bag.
    rounded_box([.78,.32,1.83],[.66,.19,1.54],.06,'dc796d')
    rounded_box([.78,.21,1.83],[.55,.035,1.39],.015,'f3e4c7')
    rounded_box([.78,.18,1.83],[.49,.025,1.30],.012,'d77770')
    rounded_box([1.08,.27,1.99],[.11,.11,1.45],.035,'eab65e')
    rounded_box([1.08,.27,2.69],[.12,.12,.19],.04,'d98d9b')
    def line(points, radius, tint):
        for a,b in zip(points,points[1:]):
            tube(a,b,radius,radius,tint)
    line([[-.32,.05,2.22],[-.30,.05,2.48],[0,.05,2.64],[.30,.05,2.48],[.32,.05,2.22]],.075,'7553a9')
    for x in (-.55,.55):
        line([[x,.48,.48],[x*1.3,.73,1.25],[x*1.2,.65,2.09],[x*.75,.42,2.19]],.095,'674a9a')
    rounded_box([0,0,1.25],[1.68,.98,2.10],.35,'9272ca')
    rounded_box([0,-.01,.38],[1.55,.91,.36],.16,'7455aa')
    for x in (-.83,.83):
        rounded_box([x,0,.90],[.28,.69,.72],.12,'b49add')
    rounded_box([0,-.54,.93],[1.30,.39,.86],.18,'d58994')
    line([[-.70,-.44,1.20],[-.69,-.44,1.80],[-.53,-.43,2.10],[0,-.43,2.20],[.53,-.43,2.10],[.69,-.44,1.80],[.70,-.44,1.20]],.024,'e2b66e')
    line([[-.53,-.71,1.14],[-.34,-.72,1.25],[0,-.73,1.28],[.34,-.72,1.25],[.53,-.71,1.14]],.023,'f2c27a')
    rounded_box([.48,-.76,1.07],[.085,.055,.18],.03,'f2c27a')
    tube([0,-.73,.83],[0,-.76,.83],.20,.20,'8054a8',48)
    tube([0,-.76,.83],[0,-.78,.83],.16,.16,'f1ca82',48)
    for x in (-.065,.065):
        rounded_box([x,-.79,.83],[.11,.018,.15],.008,'795397')


if '--backpack' in sys.argv:
    backpack()
elif '--school' in sys.argv:
    school_building()
else:
    book(-.12, .03, 0, -.13, '7050a6')
    book(.02, .01, .425, .10, 'df877b')
    book(-.08, .02, .85, -.06, '8c73bd')
    # Graduation cap: crown, mortarboard, button and gold tassel.
    tube([-.12, .04, 1.27], [-.12, .04, 1.63], .39, .46, '44305f', 48)
    rounded_box([-.12, .04, 1.65], [1.23, 1.23, .105], .045, '594278', math.pi/4)
    tube([-.12, .04, 1.705], [-.12, .04, 1.76], .072, .055, 'e9b86c')
    points = [[-.12, .04, 1.76], [.35, -.38, 1.74], [.53, -.57, 1.64], [.56, -.61, 1.35]]
    for a, b in zip(points, points[1:]):
        tube(a, b, .022, .022, 'e9b86c')
    tube([.56, -.61, 1.35], [.56, -.61, 1.20], .046, .072, 'e6a951')
    for i in range(9):
        a = i*2*math.pi/9
        x, y = .56+.049*math.cos(a), -.61+.049*math.sin(a)
        tube([x, y, 1.23], [x+.014*math.cos(a), y+.014*math.sin(a), 1.10], .012, .009, 'f1c476', 10)
    # A pencil resting beside the stack.
    p0, p1, p2 = np.array([.25, -1.08, .12]), np.array([1.42, -.69, .12]), np.array([1.65, -.61, .12])
    tube(p0, p1, .075, .075, 'e8aa52', 6)
    tube(p1, p2, .075, .012, 'd8b28a', 6)
    tube(p2, p2+(p2-p1)*.13, .018, .001, '4a3958', 12)
    direction = unit(p1-p0)
    tube(p0-direction*.06, p0, .079, .079, 'd6c2a3')
    tube(p0-direction*.17, p0-direction*.06, .078, .078, 'dc8f99')

eye = unit([4, -7, 5.1])
right = unit(np.cross([0, 0, 1], eye))
up = np.cross(eye, right)
light = unit([-3, -4, 7])
halfway = unit(light+eye)
allv = np.concatenate([m[0] for m in meshes])
projected = np.column_stack([allv @ right, allv @ up])
lo, hi = projected.min(axis=0), projected.max(axis=0)
scale = min((W-205)/(hi[0]-lo[0]), (H-150)/(hi[1]-lo[1]))
mid = (lo+hi)/2


def project(v):
    return np.column_stack([(v @ right-mid[0])*scale+W/2,
                            H/2-(v @ up-mid[1])*scale, v @ eye])


# Soft, projected contact shadow on a transparent ground plane.
shadow = Image.new('L', (W, H))
draw = ImageDraw.Draw(shadow)
for verts, _, tris, _ in meshes:
    ground = verts - np.outer(verts[:, 2]/light[2], light)
    p = project(ground)
    for tri in tris:
        draw.polygon([tuple(p[i, :2]) for i in tri], fill=48)
shadow = shadow.filter(ImageFilter.GaussianBlur(35))
rgba = np.zeros((H, W, 4), dtype=np.uint8)
rgba[:, :, :3] = [61, 38, 83]
yy, xx = np.mgrid[:H, :W]
edge = np.minimum.reduce([xx, yy, W-1-xx, H-1-yy])
rgba[:, :, 3] = (np.asarray(shadow)*np.clip(edge/65, 0, 1)).astype(np.uint8)

# Render a light-space depth map for soft shadows between the objects.
lr = unit(np.cross([0, 0, 1], light))
lu = np.cross(light, lr)
lp = np.column_stack([allv @ lr, allv @ lu])
lmin, lmax = lp.min(axis=0)-.15, lp.max(axis=0)+.15
lsize = 800
ls = (lsize-1)/(lmax-lmin)
def light_project(v):
    return np.column_stack([(v @ lr-lmin[0])*ls[0],
                            (v @ lu-lmin[1])*ls[1], v @ light])

light_depth = np.full((lsize, lsize), -np.inf)
for verts, _, tris, _ in meshes:
    p = light_project(verts)
    for tri in tris:
        a, b, c = p[list(tri)]
        x0, x1 = max(0, int(min(a[0], b[0], c[0]))), min(lsize-1, int(max(a[0], b[0], c[0]))+1)
        y0, y1 = max(0, int(min(a[1], b[1], c[1]))), min(lsize-1, int(max(a[1], b[1], c[1]))+1)
        if x0 > x1 or y0 > y1:
            continue
        den = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den) < 1e-8:
            continue
        yy, xx = np.mgrid[y0:y1+1, x0:x1+1]
        u = ((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
        v = ((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
        w = 1-u-v
        z = u*a[2]+v*b[2]+w*c[2]
        region = light_depth[y0:y1+1, x0:x1+1]
        mask = (u >= -1e-6)&(v >= -1e-6)&(w >= -1e-6)&(z > region)
        region[mask] = z[mask]

depth = np.full((H, W), -np.inf)
for verts, normals, tris, tint in meshes:
    p = project(verts)
    for tri in tris:
        ids = list(tri)
        t = p[ids]
        x0 = max(0, int(np.floor(t[:, 0].min())))
        x1 = min(W-1, int(np.ceil(t[:, 0].max())))
        y0 = max(0, int(np.floor(t[:, 1].min())))
        y1 = min(H-1, int(np.ceil(t[:, 1].max())))
        if x0 > x1 or y0 > y1:
            continue
        a, b, c = t
        den = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den) < 1e-8:
            continue
        yy, xx = np.mgrid[y0:y1+1, x0:x1+1]
        u = ((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
        v = ((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
        w = 1-u-v
        z = u*a[2]+v*b[2]+w*c[2]
        mask = (u >= -1e-6)&(v >= -1e-6)&(w >= -1e-6)&(z > depth[y0:y1+1, x0:x1+1])
        if not mask.any():
            continue
        n = (u[..., None]*normals[ids[0]]+v[..., None]*normals[ids[1]]+w[..., None]*normals[ids[2]])[mask]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
        diffuse = np.maximum(n @ light, 0)
        spec = np.maximum(n @ halfway, 0)**32
        pos = (u[..., None]*verts[ids[0]]+v[..., None]*verts[ids[1]]+w[..., None]*verts[ids[2]])[mask]
        lpix = light_project(pos)
        lx = np.rint(lpix[:, 0]).astype(int)
        ly = np.rint(lpix[:, 1]).astype(int)
        blocked = np.zeros(len(lx))
        for dx, dy in ((0, 0), (-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)):
            sample = light_depth[np.clip(ly+dy, 0, lsize-1), np.clip(lx+dx, 0, lsize-1)]
            blocked += (sample > lpix[:, 2]+.018)
        visibility = 1-.72*blocked/7
        shade = np.clip(tint*(.57+.45*(diffuse*visibility)[:, None])
                        +.14*(spec*visibility)[:, None], 0, 1)
        iy, ix = np.where(mask)
        rgba[y0+iy, x0+ix, :3] = (shade*255).astype(np.uint8)
        rgba[y0+iy, x0+ix, 3] = 255
        depth[y0+iy, x0+ix] = z[mask]

name = 'school-backpack-3d.png' if '--backpack' in sys.argv else 'school-building-3d.png' if '--school' in sys.argv else 'school-hero-3d.png'
out = Path(__file__).resolve().parents[1] / 'src/assets' / name
out.parent.mkdir(parents=True, exist_ok=True)
Image.fromarray(rgba).resize((800, 560), Image.Resampling.LANCZOS).save(out, optimize=True)
print(out)
