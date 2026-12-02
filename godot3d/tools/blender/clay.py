# 찰흙 덩어리 + 설정화 투사(D-356 시험) — 코드로 조립한 큰 머리 모델을
#   ① 몸(무기 · 얼굴 데칼 뺀 것)을 복셀 리메시로 한 덩어리로 녹이고 매끈하게(조각 이음매 · 각을 없앰)
#   ② 설정화 정면 · 옆 · 뒤 그림을 모델에 투사해 정점 색으로 입힘(천 주름 · 음영 · 털 질감을 설정화에서 그대로)
#   ③ 줄인 뒤 뼈 가중치를 원래 조각에서 옮기고, 무기 · 얼굴 데칼은 원래 것 그대로 붙여 glb로.
# 실행: bvenv/bin/python godot3d/tools/blender/clay.py <출력 폴더> [--hero=guan_yu] [--voxel=0.01] [--tris=40000] [--render]
#   결과 <출력>/<hero>_clay.glb(뼈대 · 동작 포함) — 게임은 data/heroes.gd의 glb로 고름.
# 투사 방식(설정화 맞춤):
#   - 높이: 모델 기준점(발 · 허리띠 · 수염 끝 · 두건 아래 · 머리 위) ↔ 설정화 행을 이어 붙인 구간별 선형.
#   - 가로: 같은 높이에서 모델 실루엣 폭 ↔ 설정화 실루엣 폭을 맞춤(부위 비율이 달라도 옷 · 수염이 제 자리에 앉게).
#   - 정점 법선으로 정면 · 옆 · 뒤 가중 섞기, 위 · 아래 면은 원래 재질 색.
#   - 투사 색이 그 자리 원래 재질 색과 너무 다르면(어긋남 · 다른 부위) 원래 재질 색으로 — 얼굴 · 금 장식처럼 작은 부위는 원래 색 그대로.
import math, os, sys, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lowpoly as lp

OUT, FLAGS = lp.args()
def flag(name, default):
    return next((f.split("=", 1)[1] for f in FLAGS if f.startswith("--%s=" % name)), default)
HERO = flag("hero", "guan_yu")
VOXEL = float(flag("voxel", "0.01"))
TRIS = int(flag("tris", "40000"))
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")

CFG = {
    "guan_yu": dict(
        script="guan_yu.py", flags=["--cute"], concept="art/concept/guan_yu_v2.webp",
        views={"front": (128, 682), "side": (835, 1170), "back": (1322, 1875)},   # 설정화 가로 범위(px)
        rows={"top": 130, "band": 285, "beard": 675, "belt": 715, "foot": 944},  # 설정화 정면 가운데 줄 기준 행(px)
        weapon={"wgreen", "wgold", "silver", "weye"}, decal="face_decal",
        project={"green", "dkgreen", "sash", "beard", "black", "brown"},       # 설정화 색을 받는 재질(나머지는 원래 색)
        band_mat="green", beard_mat="beard", belt_mat="brown"),
}[HERO]

# ── 1. 원래 모델 만들기(같은 프로세스에서 — 뼈대 · 동작까지) ──
TMP = os.path.join(OUT, "_src")
os.makedirs(TMP, exist_ok=True)
sys.argv = [CFG["script"], TMP] + CFG["flags"]
runpy.run_path(os.path.join(HERE, CFG["script"]), run_name="__main__")
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
src = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_mesh") and o.parent == rig)
for o in bpy.data.objects:   # 동작 끔(쉰 자세 그대로 작업)
    if o.animation_data:
        o.animation_data.action = None
bpy.context.scene.frame_set(0)
lp._reset_pose(rig)   # 마지막 동작의 자세가 남아 있으면 지움(쉰 자세로 렌더 · 작업)


def subset(obj, keep, name):
    """obj 복사본에서 재질 이름이 keep(함수)에 맞는 면만 남김."""
    o = obj.copy()
    o.data = obj.data.copy()
    o.name = name
    bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    mats = [m.name if m else "" for m in o.data.materials]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(mats[f.material_index])], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


body0 = subset(src, lambda m: m not in CFG["weapon"] and m != CFG["decal"], "body_src")
weapon = subset(src, lambda m: m in CFG["weapon"], "weapon")
decal = subset(src, lambda m: m == CFG["decal"], "face_decal")
src.hide_render = True
src.hide_set(True)

# ── 2. 몸을 찰흙 덩어리로: 복셀 리메시 → 매끈하게 → 줄이기 ──
body = body0.copy()
body.data = body0.data.copy()
body.name = HERO + "_clay"
bpy.context.scene.collection.objects.link(body)
body.modifiers.clear()
body.vertex_groups.clear()
bpy.context.view_layer.objects.active = body
for o in bpy.context.selected_objects:
    o.select_set(False)
body.select_set(True)
md = body.modifiers.new("remesh", "REMESH")
md.mode = "VOXEL"
md.voxel_size = VOXEL
md.adaptivity = 0.0
bpy.ops.object.modifier_apply(modifier=md.name)
md = body.modifiers.new("smooth", "SMOOTH")
md.factor = 0.5
md.iterations = 4
bpy.ops.object.modifier_apply(modifier=md.name)
n_tri = sum(len(p.vertices) - 2 for p in body.data.polygons)
if n_tri > TRIS:
    md = body.modifiers.new("dec", "DECIMATE")
    md.ratio = TRIS / n_tri
    bpy.ops.object.modifier_apply(modifier=md.name)
bpy.ops.object.shade_smooth()
print("CLAY remesh tris %d → %d" % (n_tri, sum(len(p.vertices) - 2 for p in body.data.polygons)))

# ── 3. 뼈 가중치: 원래 조각에서 가장 가까운 면 것을 옮김 ──
for g in body0.vertex_groups:
    body.vertex_groups.new(name=g.name)
md = body.modifiers.new("wt", "DATA_TRANSFER")
md.object = body0
md.use_vert_data = True
md.data_types_verts = {"VGROUP_WEIGHTS"}
md.vert_mapping = "POLYINTERP_NEAREST"
md.layers_vgroup_select_src = "ALL"
md.layers_vgroup_select_dst = "NAME"
bpy.ops.object.modifier_apply(modifier=md.name)
body.parent = rig
body.modifiers.new("rig", "ARMATURE").object = rig

# ── 4. 설정화 투사 → 정점 색 ──
img = Image.open(os.path.join(ROOT, CFG["concept"])).convert("RGB")
IM = np.asarray(img).astype(np.float32)
H, W = IM.shape[:2]


def is_fg(c):
    return (c.max() - c.min()) > 28 or c.max() < 170


FG = ((IM.max(axis=2) - IM.min(axis=2)) > 28) | (IM.max(axis=2) < 170)
ext = {}   # 보기마다 행별 실루엣 [왼, 오른]
for v, (x0, x1) in CFG["views"].items():
    e = np.full((H, 2), -1.0)
    for y in range(H):
        xs = np.nonzero(FG[y, x0:x1])[0]
        if len(xs):
            e[y] = (x0 + xs[0], x0 + xs[-1])
    ext[v] = e

# 원래 몸 조각: 면 → 재질 이름 · 색
mats0 = [m.name if m else "" for m in body0.data.materials]
def mat_rgb(m):
    if not m or not m.node_tree:
        return np.array([128.0, 128.0, 128.0])
    c = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
    return np.array([max(0.0, min(1.0, x)) ** (1 / 2.2) * 255 for x in c[:3]])
matcol = [mat_rgb(m) for m in body0.data.materials]
V0 = body0.data.vertices
bvh = BVHTree.FromPolygons([v.co.copy() for v in V0], [tuple(p.vertices) for p in body0.data.polygons])
pmat = [p.material_index for p in body0.data.polygons]

# 모델 기준점(높이)
def zs_of(mname, sel=lambda co: True):
    mi = mats0.index(mname)
    return [V0[i].co.z for p in body0.data.polygons if p.material_index == mi for i in p.vertices if sel(V0[i].co)]
top = max(v.co.z for v in body.data.vertices)
front_c = lambda co: abs(co.x) < 0.12 and co.y < -0.15
band = min(zs_of(CFG["band_mat"], lambda co: front_c(co) and co.z > 1.0))
beard = min(zs_of(CFG["beard_mat"], front_c))
belt = float(np.mean(zs_of(CFG["belt_mat"], front_c)))
r = CFG["rows"]
ZK = [0.0, belt, beard, band, top]
RK = [r["foot"], r["belt"], r["beard"], r["band"], r["top"]]
if beard <= belt:   # 수염 끝이 허리띠보다 아래면 순서만 지킴
    ZK, RK = [0.0, belt, band, top], [r["foot"], r["belt"], r["band"], r["top"]]
print("CLAY 기준점 z", [round(z, 3) for z in ZK], "↔ 행", RK)
def row_of(z):
    return float(np.interp(z, ZK, RK))

# 모델 실루엣(높이 0.01 칸마다 x · y 범위)
VB = body.data.vertices
co = np.array([v.co[:] for v in VB])
nb = int(math.ceil(top / 0.01)) + 2
mx = np.full((nb, 4), np.nan)
idx = np.clip((co[:, 2] / 0.01).astype(int), 0, nb - 1)
for k in range(nb):
    s = co[idx == k]
    if len(s):
        mx[k] = (s[:, 0].min(), s[:, 0].max(), s[:, 1].min(), s[:, 1].max())
for c in range(4):   # 빈 칸 메움
    good = ~np.isnan(mx[:, c])
    mx[:, c] = np.interp(np.arange(nb), np.nonzero(good)[0], mx[good, c])


def sample(view, row, u):
    y = int(round(row))
    if not (0 <= y < H):
        return None
    x = int(round(u))
    if not (0 <= x < W) or not FG[y, x]:
        return None
    return IM[max(0, y - 1):y + 2, max(0, x - 1):x + 2].reshape(-1, 3).mean(axis=0)


body.data.calc_normals() if hasattr(body.data, "calc_normals") else None
cols = np.zeros((len(VB), 3))
n_acc = n_fb = 0
for i, v in enumerate(VB):
    p = v.co
    n = v.normal
    loc, nrm, fi, dist = bvh.find_nearest(p)
    mname = mats0[pmat[fi]] if fi is not None else ""
    base = matcol[pmat[fi]] if fi is not None else np.array([128.0, 128.0, 128.0])
    if mname not in CFG["project"]:
        cols[i] = base
        continue
    k = min(nb - 1, max(0, int(p.z / 0.01)))
    x0, x1, y0, y1 = mx[k]
    row = row_of(p.z)
    ws, cs = [], []
    for view, w in (("front", max(0.0, -n.y) ** 2), ("back", max(0.0, n.y) ** 2), ("side", n.x ** 2)):
        if w < 0.02:
            continue
        L, Rr = ext[view][int(round(min(H - 1, max(0, row))))]
        if L < 0:
            continue
        if view == "front":
            t = (p.x - x0) / max(1e-4, x1 - x0)
        elif view == "back":
            t = (x1 - p.x) / max(1e-4, x1 - x0)
        else:
            t = (y1 - p.y) / max(1e-4, y1 - y0)
        c = sample(view, row, L + t * (Rr - L))
        if c is None or np.linalg.norm(c - base) > 75 or int(np.argmax(c)) != int(np.argmax(base)):   # 어긋났거나 다른 부위 색(가장 센 색 채널이 다름 포함) → 원래 색
            c = base
            n_fb += 1
        else:
            c = 0.85 * c + 0.15 * base
            n_acc += 1
        ws.append(w)
        cs.append(c)
    wt = max(0.0, abs(n.z)) ** 2 * 0.7   # 위 · 아래 면은 원래 색 쪽으로
    ws.append(wt)
    cs.append(base)
    ws = np.array(ws)
    cols[i] = (np.array(cs) * ws[:, None]).sum(axis=0) / max(1e-6, ws.sum())
print("CLAY 투사 받음 %d · 원래 색 %d" % (n_acc, n_fb))

ca = body.data.color_attributes.new("Col", "BYTE_COLOR", "POINT")
for i, c in enumerate(cols):
    ca.data[i].color_srgb = (c[0] / 255, c[1] / 255, c[2] / 255, 1.0)
body.data.materials.clear()
m = bpy.data.materials.new(HERO + "_clay")
m.use_nodes = True
nt = m.node_tree
cn = nt.nodes.new("ShaderNodeVertexColor")
cn.layer_name = "Col"
bsdf = nt.nodes["Principled BSDF"]
nt.links.new(cn.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.8
body.data.materials.append(m)

# ── 5. 얼굴 데칼을 새 얼굴 곡면에 다시 붙임 ──
bpy.context.view_layer.objects.active = decal
sw = decal.modifiers.new("wrap", "SHRINKWRAP")
sw.target = body
sw.wrap_method = "PROJECT"
sw.use_project_y = True
sw.use_negative_direction = sw.use_positive_direction = True
sw.offset = 0.006
decal.modifiers.move(len(decal.modifiers) - 1, 0)   # 뼈 변형보다 앞에
bpy.ops.object.modifier_apply(modifier="wrap")
for o in (weapon, decal):
    o.parent = rig

objs = [body, weapon, decal]
bpy.data.objects.remove(body0)
print("TRIS", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs))
if "--render" in FLAGS:
    lp._reset_pose(rig)
    lp.render_views(OUT, HERO + "_clay", center_z=1.0, ortho=2.5)
lp.export(os.path.join(OUT, HERO + "_clay.glb"), [rig] + objs, animated=True)
print("DONE")
