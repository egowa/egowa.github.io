# EXR 라이트맵을 OIDN으로 노이즈 제거하고, 장면의 색 관리(AgX)를 적용해 PNG로 저장한다.
# 실행: python denoise.py in.exr out.png [exposure]
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, sys
src, dst = sys.argv[-3], sys.argv[-2]
exposure = float(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
img = bpy.data.images.load(src)
w, h = img.size
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); S.collection.objects.link(cam); S.camera = cam
S.render.engine = 'CYCLES'; S.cycles.samples = 1; S.cycles.device = 'CPU'
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = w, h, 100
S.render.film_transparent = False
ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree')
ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
n_img = ng.nodes.new('CompositorNodeImage'); n_img.image = img
n_dn = ng.nodes.new('CompositorNodeDenoise')
try: n_dn.inputs['HDR'].default_value = True
except Exception: pass
out = ng.nodes.new('NodeGroupOutput')
ng.links.new(n_img.outputs['Image'], n_dn.inputs['Image'])
ng.links.new(n_dn.outputs['Image'], out.inputs['Image'])
S.compositing_node_group = ng
S.render.use_compositing = True
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
S.view_settings.exposure = exposure
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_depth = '8'
S.render.filepath = dst
bpy.ops.render.render(write_still=True)
print('denoised ->', dst)
