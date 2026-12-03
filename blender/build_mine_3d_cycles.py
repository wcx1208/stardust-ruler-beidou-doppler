#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02-工程中间产物(Workspace)/blender/build_mine_3d_cycles.py
Blender 4.2 LTS Cycles CUDA/OptiX GPU Path-Traced Scene Generator (Act 7: Open-Pit Mine)
Strictly preserves 100.00% identical terrain math (eval_mine_z_with_road, road_point),
camera math (28mm/36mm, Bezier trajectory), 3 haul-truck path ranges ([0.76,0.96],
[0.56,0.74], [0.42,0.58]), and SDR spoof tower tip coordinate for 0.00px parity
with src/scenes/scene07_antispoof.js.
"""

import argparse
import math
import os
import random
import sys
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
DEFAULT_ASSETS_DIR = os.path.join(PROJECT_ROOT, "01-输入素材库(Inputs)", "assets")
DEFAULT_OUT_DIR = os.path.join(PROJECT_ROOT, "01-输入素材库(Inputs)", "blender_renders", "act07_mine_cycles")

TOTAL_FRAMES = 720
FPS = 30
PREVIEW_FRAMES = [60, 210, 360, 540]


def parse_cli():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Blender 4.2 Cycles Act 7 Open-Pit Mine generator")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Output directory for rendered frames")
    parser.add_argument("--assets-dir", default=DEFAULT_ASSETS_DIR, help="Path to textures/HDRI directory")
    parser.add_argument("--samples", type=int, default=48, help="Cycles render samples")
    parser.add_argument("--res-scale", type=int, default=100, help="Resolution percentage (e.g. 100)")
    parser.add_argument("--preview", action="store_true", help="Render hero preview frames (60,210,360,540)")
    parser.add_argument("--start", type=int, default=1, help="Start frame (1..720)")
    parser.add_argument("--end", type=int, default=TOTAL_FRAMES, help="End frame (1..720)")
    parser.add_argument("--step", type=int, default=1, help="Frame step")
    parser.add_argument("--quality", type=int, default=95, help="JPEG quality")
    parser.add_argument("--frames", default="", help="Optional comma-separated frame list")
    return parser.parse_args(argv)


CFG = parse_cli()
ASSETS_DIR = os.path.abspath(CFG.assets_dir)
OUT_DIR = os.path.abspath(CFG.out)
os.makedirs(OUT_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Exact Mathematical Contract with Three.js scene07_antispoof.js (100% identical)
#    Coordinate mapping: Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b)
# ---------------------------------------------------------------------------
def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0 if abs(e1 - e0) > 1e-8 else 1.0))
    return t * t * (3.0 - 2.0 * t)


def ease_cubic_inout(t):
    u = clamp(t)
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) * 0.5


def ridge_noise(x, y):
    v = 0.0
    v += 1.05 * math.sin(x * 0.075 + 0.4) * math.cos(y * 0.068 - 0.6)
    v += 0.62 * math.sin(x * 0.145 - y * 0.11 + 1.3)
    v += 0.34 * math.cos(x * 0.24 + y * 0.21 - 0.8)
    v += 0.18 * math.sin(x * 0.44 - y * 0.39 + 2.1)
    return v


def crag_ridge(x, y):
    r1 = 1.0 - abs(math.sin(x * 0.042 + y * 0.028 + 0.7))
    r2 = 1.0 - abs(math.sin(x * 0.088 - y * 0.065 + 1.9))
    r3 = 1.0 - abs(math.cos(x * 0.165 + y * 0.145 - 0.4))
    return (r1 * r1) * 0.58 + (r2 * r2) * 0.28 + (r3 * r3) * 0.14


def road_point(s):
    s = clamp(s)
    ang = -2.35 + s * 4.55
    r_ell = lerp(24.5, 11.2, s)
    x = r_ell * 1.18 * math.cos(ang)
    y = r_ell * 0.92 * math.sin(ang)
    t_r = clamp((r_ell - 7.0) / 27.0)
    z = -8.2 + t_r * 14.5 + 0.15
    return Vector((x, y, z))


ROAD_SAMPLES = [road_point(i / 180.0) for i in range(181)]


def eval_mine_z_base(x, y):
    ang = math.atan2(y, x)
    r_ell = math.hypot(x / 1.18, y / 0.92)
    r_org = r_ell + 1.10 * math.sin(ang * 3.0 + 0.55) + 0.55 * math.cos(ang * 5.0 - 0.9) + 0.38 * ridge_noise(x, y)

    if r_org <= 7.0:
        return -8.5 + 0.22 * math.sin(x * 0.32) * math.cos(y * 0.32)

    if r_org <= 33.0:
        t = (r_org - 7.0) / 26.0
        step_u = t * 8.0
        idx = math.floor(step_u)
        frac = step_u - idx
        riser = smoothstep(0.62, 0.96, frac)
        z_pit = -8.5 + ((idx + riser) / 8.0) * 14.5
        wall_rough = 0.16 * ridge_noise(x * 1.4, y * 1.4) * smoothstep(0.50, 0.96, frac)
        return z_pit + wall_rough

    t_rim = clamp((r_org - 33.0) / 72.0)
    north_mask = smoothstep(-10.0, 22.0, y)
    pass_dip = 1.0 - 0.52 * math.exp(-((x + 24.0) / 20.0) ** 2) * smoothstep(25.0, 62.0, y)
    ridge = 0.35 + 0.78 * crag_ridge(x, y) + 0.22 * ridge_noise(x * 0.52, y * 0.52)
    mtn_h = (6.0 + (t_rim ** 1.20) * 16.5 * ridge * pass_dip) * north_mask + (6.0 - 2.2 * t_rim) * (1.0 - north_mask)
    return mtn_h


def eval_mine_z_with_road(x, y):
    z0 = eval_mine_z_base(x, y)
    r_ell = math.hypot(x / 1.18, y / 0.92)
    if 8.5 < r_ell < 28.5:
        min_d2 = 1e9
        best_z = z0
        for p in ROAD_SAMPLES:
            dx = x - p.x
            dy = y - p.y
            d2 = dx * dx + dy * dy
            if d2 < min_d2:
                min_d2 = d2
                best_z = p.z
        d = math.sqrt(min_d2)
        if d < 3.6:
            w = 1.0 - smoothstep(1.7, 3.6, d)
            return lerp(z0, best_z, w)
    return z0


def eval_camera_pose(u):
    p_a = Vector((-14.0, -29.5, 12.6))
    p_b = Vector((2.5, -31.5, 14.2))
    p_c = Vector((-14.5, -45.0, 20.6))

    t_a = Vector((4.0, 14.0, 7.2))
    t_b = Vector((2.4, 15.0, 6.8))
    t_c = Vector((0.5, 14.0, 7.8))

    if u < 0.54:
        k = ease_cubic_inout(u / 0.54)
        return p_a.lerp(p_b, k), t_a.lerp(t_b, k)
    k = ease_cubic_inout((u - 0.54) / 0.46)
    return p_b.lerp(p_c, k), t_b.lerp(t_c, k)


# ---------------------------------------------------------------------------
# 2. Initialize Scene & Blender 4.2 LTS Cycles CUDA/OptiX GPU Pipeline
# ---------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = CFG.res_scale
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES

scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = CFG.quality
scene.render.image_settings.color_mode = "RGB"

scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5
if hasattr(scene.render, "motion_blur_position"):
    scene.render.motion_blur_position = "CENTER"
scene.render.use_persistent_data = True

selected_backend = None
enabled_devices = []
try:
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            gpus = [d for d in cprefs.devices if d.type == backend]
            if gpus:
                for d in cprefs.devices:
                    d.use = (d.type == backend)
                selected_backend = backend
                enabled_devices = [d.name for d in gpus]
                break
        except Exception:
            continue
except Exception:
    pass

cycles = scene.cycles
cycles.device = "GPU" if selected_backend else "CPU"
cycles.samples = CFG.samples
cycles.use_adaptive_sampling = True
cycles.adaptive_threshold = 0.035
cycles.adaptive_min_samples = min(16, max(8, CFG.samples // 4))
cycles.use_denoising = True
cycles.denoiser = "OPENIMAGEDENOISE"
cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
if hasattr(cycles, "denoising_use_gpu"):
    cycles.denoising_use_gpu = bool(selected_backend)

cycles.max_bounces = 6
cycles.diffuse_bounces = 2
cycles.glossy_bounces = 3
cycles.transmission_bounces = 4
cycles.volume_bounces = 0
cycles.transparent_max_bounces = 8
cycles.sample_clamp_direct = 10.0
cycles.sample_clamp_indirect = 5.0
if hasattr(cycles, "volume_step_rate"):
    cycles.volume_step_rate = 3.0
if hasattr(cycles, "volume_max_steps"):
    cycles.volume_max_steps = 128

try:
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
except Exception:
    scene.view_settings.view_transform = "Filmic"
scene.view_settings.exposure = -0.04
scene.view_settings.gamma = 1.0


def make_mix_rgba(nodes, blend_type="MIX"):
    node = nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    fac_in = next(s for s in node.inputs if s.name == "Factor" and s.type == "VALUE")
    a_in = next(s for s in node.inputs if s.name == "A" and s.type == "RGBA")
    b_in = next(s for s in node.inputs if s.name == "B" and s.type == "RGBA")
    res_out = next(s for s in node.outputs if s.name == "Result" and s.type == "RGBA")
    return node, fac_in, a_in, b_in, res_out


def make_mix_float(nodes):
    node = nodes.new("ShaderNodeMix")
    node.data_type = "FLOAT"
    fac_in = next(s for s in node.inputs if s.name == "Factor" and s.type == "VALUE")
    a_in = next(s for s in node.inputs if s.name == "A" and s.type == "VALUE")
    b_in = next(s for s in node.inputs if s.name == "B" and s.type == "VALUE")
    res_out = next(s for s in node.outputs if s.name == "Result" and s.type == "VALUE")
    return node, fac_in, a_in, b_in, res_out


def set_bsdf(bsdf, names, val):
    for name in (names if isinstance(names, (list, tuple)) else [names]):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = val
            return bsdf.inputs[name]
    return None


def load_asset_image(filename, colorspace="sRGB"):
    path = os.path.join(ASSETS_DIR, filename)
    if not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def smooth_shade(obj, split_deg=None):
    if obj.type == "MESH" and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True
        if split_deg is not None:
            es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
            es.use_edge_angle = True
            es.split_angle = math.radians(split_deg)


# ---------------------------------------------------------------------------
# 3. Physical Nishita Golden-Sunset Sky + Belfast HDRI Blend & Dusk Zenith
# ---------------------------------------------------------------------------
world = bpy.data.worlds.new("SunsetMineWorld_Cycles")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()

w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")

# Physical Nishita Sky aligned to northwest sunset pass (-42, 88, 20)
nishita = wn.new("ShaderNodeTexSky")
nishita.sky_type = "NISHITA"
nishita.sun_disc = False
nishita.sun_elevation = math.radians(5.0)
nishita.sun_rotation = math.radians(-154.5)
nishita.altitude = 450.0
nishita.air_density = 1.45
nishita.dust_density = 2.35
nishita.ozone_density = 1.85

tc_w = wn.new("ShaderNodeTexCoord")
sep_g = wn.new("ShaderNodeSeparateXYZ")
wl.new(tc_w.outputs["Generated"], sep_g.inputs["Vector"])

hdri_img = load_asset_image("hdri_belfast_sunset_puresky_2k.hdr", "Linear Rec.709")
if hdri_img is not None:
    z_clamp = wn.new("ShaderNodeMath")
    z_clamp.operation = "MAXIMUM"
    z_clamp.inputs[1].default_value = 0.008
    wl.new(sep_g.outputs["Z"], z_clamp.inputs[0])

    comb_g = wn.new("ShaderNodeCombineXYZ")
    wl.new(sep_g.outputs["X"], comb_g.inputs["X"])
    wl.new(sep_g.outputs["Y"], comb_g.inputs["Y"])
    wl.new(z_clamp.outputs["Value"], comb_g.inputs["Z"])

    mp = wn.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(-157.5))
    wl.new(comb_g.outputs["Vector"], mp.inputs["Vector"])

    env = wn.new("ShaderNodeTexEnvironment")
    env.image = hdri_img
    wl.new(mp.outputs["Vector"], env.inputs["Vector"])

    # Blend physical Nishita with Belfast Sunset HDRI
    _, b_fac, b_a, b_b, sky_raw = make_mix_rgba(wn, "MIX")
    b_fac.default_value = 0.42
    wl.new(nishita.outputs["Color"], b_a)
    wl.new(env.outputs["Color"], b_b)
else:
    sky_raw = nishita.outputs["Color"]

hsv = wn.new("ShaderNodeHueSaturation")
hsv.inputs["Saturation"].default_value = 1.32
hsv.inputs["Value"].default_value = 0.56
wl.new(sky_raw, hsv.inputs["Color"])

# Hue-preserving Reinhard soft compression so sky highlights never blow out
sep_c = wn.new("ShaderNodeSeparateColor")
wl.new(hsv.outputs["Color"], sep_c.inputs["Color"])

max_rg = wn.new("ShaderNodeMath"); max_rg.operation = "MAXIMUM"
wl.new(sep_c.outputs["Red"], max_rg.inputs[0])
wl.new(sep_c.outputs["Green"], max_rg.inputs[1])

max_rgb = wn.new("ShaderNodeMath"); max_rgb.operation = "MAXIMUM"
wl.new(max_rg.outputs["Value"], max_rgb.inputs[0])
wl.new(sep_c.outputs["Blue"], max_rgb.inputs[1])

denom = wn.new("ShaderNodeMath"); denom.operation = "ADD"
denom.inputs[1].default_value = 1.0
wl.new(max_rgb.outputs["Value"], denom.inputs[0])

gain = wn.new("ShaderNodeMath"); gain.operation = "DIVIDE"
gain.inputs[0].default_value = 1.50
wl.new(denom.outputs["Value"], gain.inputs[1])

comb_c = wn.new("ShaderNodeCombineColor")
for ch in ("Red", "Green", "Blue"):
    mul_ch = wn.new("ShaderNodeMath"); mul_ch.operation = "MULTIPLY"
    wl.new(sep_c.outputs[ch], mul_ch.inputs[0])
    wl.new(gain.outputs["Value"], mul_ch.inputs[1])
    wl.new(mul_ch.outputs["Value"], comb_c.inputs[ch])

# Deep dusk slate-blue gradient at upper sky altitude
alt_tint = wn.new("ShaderNodeMapRange")
alt_tint.clamp = True
alt_tint.inputs["From Min"].default_value = 0.06
alt_tint.inputs["From Max"].default_value = 0.28
alt_tint.inputs["To Min"].default_value = 0.0
alt_tint.inputs["To Max"].default_value = 0.62
wl.new(sep_g.outputs["Z"], alt_tint.inputs["Value"])

_, zt_fac, zt_a, zt_b, zt_res = make_mix_rgba(wn, "MIX")
zt_b.default_value = (0.045, 0.085, 0.22, 1.0)
wl.new(alt_tint.outputs["Result"], zt_fac)
wl.new(comb_c.outputs["Color"], zt_a)

w_bg.inputs["Strength"].default_value = 0.88
wl.new(zt_res, w_bg.inputs["Color"])
wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


# ---------------------------------------------------------------------------
# 4. PBR Displacement/Bump Rock Strata, Twin Tire Ruts & Volumetric Haze/Clouds/Dust
# ---------------------------------------------------------------------------
def make_mine_rock_material():
    """Cycles PBR rock strata (pbr_rock_face_03 + pbr_red_laterite_soil_stones) with steep-wall displacement."""
    mat = bpy.data.materials.new("MineStrataPBR_Cycles")
    mat.use_nodes = True
    if hasattr(mat, "displacement_method"):
        mat.displacement_method = "BOTH"
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")

    geom = n.new("ShaderNodeNewGeometry")
    tc = n.new("ShaderNodeTexCoord")
    sep_pos = n.new("ShaderNodeSeparateXYZ")
    sep_nrm = n.new("ShaderNodeSeparateXYZ")
    l.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    l.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    flat_mask = n.new("ShaderNodeMapRange")
    flat_mask.clamp = True
    flat_mask.inputs["From Min"].default_value = 0.80
    flat_mask.inputs["From Max"].default_value = 0.94
    l.new(sep_nrm.outputs["Z"], flat_mask.inputs["Value"])

    rock_diff_img = load_asset_image("pbr_rock_face_03_diff_2k.jpg", "sRGB")
    rock_nor_img = load_asset_image("pbr_rock_face_03_nor_2k.jpg", "Non-Color")
    rock_rgh_img = load_asset_image("pbr_rock_face_03_rough_2k.jpg", "Non-Color")
    soil_diff_img = load_asset_image("pbr_red_laterite_soil_stones_diff_2k.jpg", "sRGB")
    soil_nor_img = load_asset_image("pbr_red_laterite_soil_stones_nor_2k.jpg", "Non-Color")
    soil_rgh_img = load_asset_image("pbr_red_laterite_soil_stones_rough_2k.jpg", "Non-Color")

    if rock_diff_img and soil_diff_img:
        def make_box_tex(img, scale_xyz):
            mp = n.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = scale_xyz
            l.new(tc.outputs["Object"], mp.inputs["Vector"])
            tx = n.new("ShaderNodeTexImage")
            tx.image = img
            tx.projection = "BOX"
            tx.projection_blend = 0.35
            l.new(mp.outputs["Vector"], tx.inputs["Vector"])
            return tx

        t_rk_d = make_box_tex(rock_diff_img, (0.068, 0.068, 0.068))
        t_rk_n = make_box_tex(rock_nor_img, (0.068, 0.068, 0.068))
        t_rk_r = make_box_tex(rock_rgh_img, (0.068, 0.068, 0.068))
        t_sl_d = make_box_tex(soil_diff_img, (0.095, 0.095, 0.095))
        t_sl_n = make_box_tex(soil_nor_img, (0.095, 0.095, 0.095))
        t_sl_r = make_box_tex(soil_rgh_img, (0.095, 0.095, 0.095))

        z_scale = n.new("ShaderNodeMath"); z_scale.operation = "MULTIPLY"; z_scale.inputs[1].default_value = 0.22
        l.new(sep_pos.outputs["Z"], z_scale.inputs[0])
        z_wave = n.new("ShaderNodeMath"); z_wave.operation = "PINGPONG"; z_wave.inputs[1].default_value = 1.0
        l.new(z_scale.outputs["Value"], z_wave.inputs[0])

        strata_tint = n.new("ShaderNodeValToRGB")
        st = strata_tint.color_ramp
        st.elements[0].position = 0.0; st.elements[0].color = (0.38, 0.36, 0.44, 1.0)
        st.elements[1].position = 0.45; st.elements[1].color = (0.92, 0.48, 0.28, 1.0)
        e2 = st.elements.new(0.85); e2.color = (1.0, 0.68, 0.38, 1.0)
        l.new(z_wave.outputs["Value"], strata_tint.inputs["Fac"])

        _, rk_fac, rk_a, rk_b, rk_tinted = make_mix_rgba(n, "MULTIPLY")
        rk_fac.default_value = 0.72
        l.new(t_rk_d.outputs["Color"], rk_a)
        l.new(strata_tint.outputs["Color"], rk_b)

        _, col_fac, col_a, col_b, col_base = make_mix_rgba(n, "MIX")
        l.new(flat_mask.outputs["Result"], col_fac)
        l.new(rk_tinted, col_a)
        l.new(t_sl_d.outputs["Color"], col_b)

        rk_rbw = n.new("ShaderNodeRGBToBW"); l.new(t_rk_r.outputs["Color"], rk_rbw.inputs["Color"])
        sl_rbw = n.new("ShaderNodeRGBToBW"); l.new(t_sl_r.outputs["Color"], sl_rbw.inputs["Color"])
        _, rgh_f, rgh_a, rgh_b, rgh_res = make_mix_float(n)
        l.new(flat_mask.outputs["Result"], rgh_f)
        l.new(rk_rbw.outputs["Val"], rgh_a)
        l.new(sl_rbw.outputs["Val"], rgh_b)

        _, nor_fac, nor_a, nor_b, nor_col = make_mix_rgba(n, "MIX")
        l.new(flat_mask.outputs["Result"], nor_fac)
        l.new(t_rk_n.outputs["Color"], nor_a)
        l.new(t_sl_n.outputs["Color"], nor_b)

        nmap = n.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.25
        l.new(nor_col, nmap.inputs["Color"])
        l.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        l.new(rgh_res, bsdf.inputs["Roughness"])

        # True Cycles micro-displacement strictly masked to steep bench walls (zero road height shift!)
        wall_mask = n.new("ShaderNodeMath")
        wall_mask.operation = "SUBTRACT"
        wall_mask.inputs[0].default_value = 1.0
        l.new(flat_mask.outputs["Result"], wall_mask.inputs[1])

        rk_hbw = n.new("ShaderNodeRGBToBW")
        l.new(t_rk_d.outputs["Color"], rk_hbw.inputs["Color"])
        disp_scale = n.new("ShaderNodeMath")
        disp_scale.operation = "MULTIPLY"
        l.new(wall_mask.outputs["Value"], disp_scale.inputs[0])
        disp_scale.inputs[1].default_value = 0.14

        disp = n.new("ShaderNodeDisplacement")
        disp.inputs["Midlevel"].default_value = 0.5
        l.new(rk_hbw.outputs["Val"], disp.inputs["Height"])
        l.new(disp_scale.outputs["Value"], disp.inputs["Scale"])
        l.new(disp.outputs["Displacement"], out.inputs["Displacement"])

        # Subtle distance aerial haze
        aerial_mask = n.new("ShaderNodeMapRange"); aerial_mask.clamp = True
        aerial_mask.inputs["From Min"].default_value = 40.0
        aerial_mask.inputs["From Max"].default_value = 125.0
        aerial_mask.inputs["To Min"].default_value = 0.0
        aerial_mask.inputs["To Max"].default_value = 0.36
        l.new(sep_pos.outputs["Y"], aerial_mask.inputs["Value"])

        _, ma_fac, ma_a, ma_b, ma_res = make_mix_rgba(n, "MIX")
        ma_b.default_value = (0.20, 0.22, 0.34, 1.0)
        l.new(aerial_mask.outputs["Result"], ma_fac)
        l.new(col_base, ma_a)

        l.new(ma_res, bsdf.inputs["Base Color"])
        set_bsdf(bsdf, "Specular IOR Level", 0.42)
        l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    set_bsdf(bsdf, "Base Color", (0.36, 0.16, 0.08, 1.0))
    set_bsdf(bsdf, "Roughness", 0.78)
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_haul_road_ruts_material():
    """Haul road PBR blending red laterite soil with compacted twin heavy-truck tire ruts (u=0.31 & u=0.69)."""
    mat = bpy.data.materials.new("HaulRoadTireRutsPBR_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")

    uv = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(uv.outputs["UV"], sep.inputs["Vector"])

    rut_ramp = n.new("ShaderNodeValToRGB")
    rr = rut_ramp.color_ramp
    rr.interpolation = "LINEAR"
    rr.elements[0].position = 0.0; rr.elements[0].color = (0.21, 0.12, 0.075, 1.0)
    rr.elements[1].position = 0.22; rr.elements[1].color = (0.19, 0.105, 0.068, 1.0)
    for pos, col in [
        (0.28, (0.062, 0.040, 0.030, 1.0)),
        (0.35, (0.068, 0.044, 0.033, 1.0)),
        (0.43, (0.18, 0.10, 0.065, 1.0)),
        (0.57, (0.18, 0.10, 0.065, 1.0)),
        (0.65, (0.068, 0.044, 0.033, 1.0)),
        (0.72, (0.062, 0.040, 0.030, 1.0)),
        (0.78, (0.19, 0.105, 0.068, 1.0)),
        (1.00, (0.21, 0.12, 0.075, 1.0)),
    ]:
        el = rr.elements.new(pos)
        el.color = col
    l.new(sep.outputs["X"], rut_ramp.inputs["Fac"])

    soil_diff = load_asset_image("pbr_red_laterite_soil_stones_diff_2k.jpg", "sRGB")
    if soil_diff:
        mp_s = n.new("ShaderNodeMapping")
        mp_s.inputs["Scale"].default_value = (1.8, 3.6, 1.0)
        l.new(uv.outputs["UV"], mp_s.inputs["Vector"])
        tx_s = n.new("ShaderNodeTexImage")
        tx_s.image = soil_diff
        l.new(mp_s.outputs["Vector"], tx_s.inputs["Vector"])
        _, s_fac, s_a, s_b, s_col = make_mix_rgba(n, "MULTIPLY")
        s_fac.default_value = 0.55
        l.new(rut_ramp.outputs["Color"], s_a)
        l.new(tx_s.outputs["Color"], s_b)
        l.new(s_col, bsdf.inputs["Base Color"])
    else:
        l.new(rut_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    rut_depth = n.new("ShaderNodeValToRGB")
    rd = rut_depth.color_ramp
    rd.elements[0].position = 0.0; rd.elements[0].color = (0.78, 0.78, 0.78, 1.0)
    rd.elements[1].position = 0.31; rd.elements[1].color = (0.20, 0.20, 0.20, 1.0)
    rd.elements.new(0.50).color = (0.74, 0.74, 0.74, 1.0)
    rd.elements.new(0.69).color = (0.20, 0.20, 0.20, 1.0)
    rd.elements.new(1.00).color = (0.78, 0.78, 0.78, 1.0)
    l.new(sep.outputs["X"], rut_depth.inputs["Fac"])

    r_bw = n.new("ShaderNodeRGBToBW")
    l.new(rut_depth.outputs["Color"], r_bw.inputs["Color"])
    r_map = n.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.20
    r_map.inputs["From Max"].default_value = 0.78
    r_map.inputs["To Min"].default_value = 0.42
    r_map.inputs["To Max"].default_value = 0.86
    l.new(r_bw.outputs["Val"], r_map.inputs["Value"])
    l.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    tread_noise = n.new("ShaderNodeTexWave")
    tread_noise.wave_type = "BANDS"
    tread_noise.bands_direction = "Y"
    tread_noise.inputs["Scale"].default_value = 95.0
    tread_noise.inputs["Distortion"].default_value = 1.6
    l.new(uv.outputs["UV"], tread_noise.inputs["Vector"])

    h_mix = n.new("ShaderNodeMath")
    h_mix.operation = "MULTIPLY_ADD"
    h_mix.inputs[1].default_value = 0.16
    l.new(tread_noise.outputs["Fac"], h_mix.inputs[0])
    l.new(r_bw.outputs["Val"], h_mix.inputs[2])

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.70
    bump.inputs["Distance"].default_value = 0.12
    l.new(h_mix.outputs["Value"], bump.inputs["Height"])

    edge_alpha = n.new("ShaderNodeValToRGB")
    ea = edge_alpha.color_ramp
    ea.elements[0].position = 0.0; ea.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ea.elements[1].position = 0.14; ea.elements[1].color = (0.95, 0.95, 0.95, 1.0)
    ea.elements.new(0.86).color = (0.95, 0.95, 0.95, 1.0)
    ea.elements.new(1.00).color = (0.0, 0.0, 0.0, 1.0)
    l.new(sep.outputs["X"], edge_alpha.inputs["Fac"])

    set_bsdf(bsdf, "Specular IOR Level", 0.48)
    l.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    l.new(edge_alpha.outputs["Color"], bsdf.inputs["Alpha"])
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_simple_pbr(name, rgba, metallic=0.1, roughness=0.35, coat=0.0, emission=None, em_strength=0.0, transmission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf(bsdf, "Base Color", rgba)
    set_bsdf(bsdf, "Metallic", metallic)
    set_bsdf(bsdf, "Roughness", roughness)
    if coat > 0:
        set_bsdf(bsdf, "Coat Weight", coat)
        set_bsdf(bsdf, "Coat Roughness", 0.06)
    if transmission > 0:
        set_bsdf(bsdf, "Transmission Weight", transmission)
        set_bsdf(bsdf, "IOR", 1.52)
    if emission is not None and em_strength > 0:
        set_bsdf(bsdf, "Emission Color", emission)
        set_bsdf(bsdf, "Emission Strength", em_strength)
    return mat


def make_dusty_truck_paint():
    """Industrial amber-yellow mining truck paint with subtle lower-chassis dust weathering."""
    mat = bpy.data.materials.new("TruckIndustrialAmber_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.30)
    set_bsdf(bsdf, "Coat Weight", 0.62)
    set_bsdf(bsdf, "Coat Roughness", 0.12)
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs["Vector"])

    dust_z = n.new("ShaderNodeMapRange")
    dust_z.clamp = True
    dust_z.inputs["From Min"].default_value = 0.50
    dust_z.inputs["From Max"].default_value = 1.35
    dust_z.inputs["To Min"].default_value = 0.45
    dust_z.inputs["To Max"].default_value = 0.0
    l.new(sep.outputs["Z"], dust_z.inputs["Value"])

    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8.0
    noise.inputs["Detail"].default_value = 5.0
    l.new(tc.outputs["Object"], noise.inputs["Vector"])

    dust_fac = n.new("ShaderNodeMath")
    dust_fac.operation = "MULTIPLY"
    l.new(dust_z.outputs["Result"], dust_fac.inputs[0])
    l.new(noise.outputs["Fac"], dust_fac.inputs[1])

    _, f_c, a_c, b_c, res_c = make_mix_rgba(n, "MIX")
    a_c.default_value = (0.80, 0.40, 0.045, 1.0)
    b_c.default_value = (0.48, 0.30, 0.16, 1.0)
    l.new(dust_fac.outputs["Value"], f_c)
    l.new(res_c, bsdf.inputs["Base Color"])

    r_map = n.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["To Min"].default_value = 0.28
    r_map.inputs["To Max"].default_value = 0.78
    l.new(dust_fac.outputs["Value"], r_map.inputs["Value"])
    l.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def make_tire_tread_material():
    """Deep heavy mining lug tread bump + dusty sidewall rubber."""
    mat = bpy.data.materials.new("TruckTireTread_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Base Color", (0.052, 0.050, 0.052, 1.0))
    set_bsdf(bsdf, "Metallic", 0.02)
    set_bsdf(bsdf, "Roughness", 0.84)
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 1.2
    l.new(tc.outputs["Object"], wave.inputs["Vector"])

    bands = n.new("ShaderNodeTexWave")
    bands.wave_type = "BANDS"
    bands.bands_direction = "Z"
    bands.inputs["Scale"].default_value = 18.0
    l.new(tc.outputs["Object"], bands.inputs["Vector"])

    mul_t = n.new("ShaderNodeMath")
    mul_t.operation = "MULTIPLY"
    l.new(wave.outputs["Fac"], mul_t.inputs[0])
    l.new(bands.outputs["Fac"], mul_t.inputs[1])

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.85
    bump.inputs["Distance"].default_value = 0.045
    l.new(mul_t.outputs["Value"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_dust_plume_material():
    """Cycles true Principled Volume backlit golden dust plume shader (zero sphere edge)."""
    mat = bpy.data.materials.new("TruckGoldenDustPlume_CyclesVol")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    vol = n.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.86, 0.58, 0.30, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.66
    l.new(vol.outputs["Volume"], out.inputs["Volume"])

    tc = n.new("ShaderNodeTexCoord")
    len_node = n.new("ShaderNodeVectorMath")
    len_node.operation = "LENGTH"
    l.new(tc.outputs["Object"], len_node.inputs[0])

    rad_fade = n.new("ShaderNodeMapRange")
    rad_fade.interpolation_type = "SMOOTHSTEP"
    rad_fade.clamp = True
    rad_fade.inputs["From Min"].default_value = 0.15
    rad_fade.inputs["From Max"].default_value = 0.96
    rad_fade.inputs["To Min"].default_value = 1.0
    rad_fade.inputs["To Max"].default_value = 0.0
    l.new(len_node.outputs["Value"], rad_fade.inputs["Value"])

    dust_noise = n.new("ShaderNodeTexNoise")
    dust_noise.inputs["Scale"].default_value = 2.2
    dust_noise.inputs["Detail"].default_value = 6.0
    dust_noise.inputs["Roughness"].default_value = 0.64
    l.new(tc.outputs["Object"], dust_noise.inputs["Vector"])

    n_map = n.new("ShaderNodeMapRange")
    n_map.clamp = True
    n_map.inputs["From Min"].default_value = 0.34
    n_map.inputs["From Max"].default_value = 0.78
    l.new(dust_noise.outputs["Fac"], n_map.inputs["Value"])

    a1 = n.new("ShaderNodeMath"); a1.operation = "MULTIPLY"
    l.new(rad_fade.outputs["Result"], a1.inputs[0])
    l.new(n_map.outputs["Result"], a1.inputs[1])

    dens_scale = n.new("ShaderNodeMath"); dens_scale.operation = "MULTIPLY"
    dens_scale.inputs[1].default_value = 0.44
    l.new(a1.outputs["Value"], dens_scale.inputs[0])
    l.new(dens_scale.outputs["Value"], vol.inputs["Density"])
    return mat


def make_valley_mist_material():
    """Cycles volumetric warm dusk canyon haze strictly below ridge line (z < +12m)."""
    mat = bpy.data.materials.new("SunsetValleyMist_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    vol = n.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.96, 0.64, 0.38, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.54

    geom = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geom.outputs["Position"], sep.inputs["Vector"])

    z_fog = n.new("ShaderNodeMapRange")
    z_fog.interpolation_type = "SMOOTHSTEP"
    z_fog.clamp = True
    z_fog.inputs["From Min"].default_value = -9.0
    z_fog.inputs["From Max"].default_value = 8.0
    z_fog.inputs["To Min"].default_value = 0.0028
    z_fog.inputs["To Max"].default_value = 0.0
    l.new(sep.outputs["Z"], z_fog.inputs["Value"])

    mist_noise = n.new("ShaderNodeTexNoise")
    mist_noise.inputs["Scale"].default_value = 0.035
    mist_noise.inputs["Detail"].default_value = 3.0
    l.new(geom.outputs["Position"], mist_noise.inputs["Vector"])

    n_mod = n.new("ShaderNodeMapRange")
    n_mod.clamp = True
    n_mod.inputs["From Min"].default_value = 0.3
    n_mod.inputs["From Max"].default_value = 0.75
    n_mod.inputs["To Min"].default_value = 0.65
    n_mod.inputs["To Max"].default_value = 1.25
    l.new(mist_noise.outputs["Fac"], n_mod.inputs["Value"])

    d_mul = n.new("ShaderNodeMath"); d_mul.operation = "MULTIPLY"
    l.new(z_fog.outputs["Result"], d_mul.inputs[0])
    l.new(n_mod.outputs["Result"], d_mul.inputs[1])
    l.new(d_mul.outputs["Value"], vol.inputs["Density"])
    l.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def make_distant_cloud_deck_material():
    """Sunlit volumetric sunset cloud deck behind north ridge (y > 65m, z in [21, 37]m)."""
    mat = bpy.data.materials.new("SunsetDistantCloudDeck_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    vol = n.new("ShaderNodeVolumePrincipled")
    vol.inputs["Anisotropy"].default_value = 0.66
    l.new(vol.outputs["Volume"], out.inputs["Volume"])

    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sep.inputs["Vector"])

    col_grad = n.new("ShaderNodeValToRGB")
    col_grad.color_ramp.elements[0].position = 0.15
    col_grad.color_ramp.elements[0].color = (0.74, 0.42, 0.36, 1.0)
    col_grad.color_ramp.elements[1].position = 0.85
    col_grad.color_ramp.elements[1].color = (1.0, 0.86, 0.64, 1.0)
    l.new(sep.outputs["Z"], col_grad.inputs["Fac"])
    l.new(col_grad.outputs["Color"], vol.inputs["Color"])

    def bell(inp):
        up = n.new("ShaderNodeMapRange"); up.interpolation_type = "SMOOTHSTEP"; up.clamp = True
        up.inputs["From Min"].default_value = 0.0; up.inputs["From Max"].default_value = 0.25
        l.new(inp, up.inputs["Value"])
        dn = n.new("ShaderNodeMapRange"); dn.interpolation_type = "SMOOTHSTEP"; dn.clamp = True
        dn.inputs["From Min"].default_value = 0.72; dn.inputs["From Max"].default_value = 1.0
        dn.inputs["To Min"].default_value = 1.0; dn.inputs["To Max"].default_value = 0.0
        l.new(inp, dn.inputs["Value"])
        m = n.new("ShaderNodeMath"); m.operation = "MULTIPLY"
        l.new(up.outputs["Result"], m.inputs[0]); l.new(dn.outputs["Result"], m.inputs[1])
        return m.outputs["Value"]

    ex = bell(sep.outputs["X"])
    ey = bell(sep.outputs["Y"])
    ez = bell(sep.outputs["Z"])
    exy = n.new("ShaderNodeMath"); exy.operation = "MULTIPLY"; l.new(ex, exy.inputs[0]); l.new(ey, exy.inputs[1])
    exyz = n.new("ShaderNodeMath"); exyz.operation = "MULTIPLY"; l.new(exy.outputs["Value"], exyz.inputs[0]); l.new(ez, exyz.inputs[1])

    geom = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.032, 0.048, 0.14)
    l.new(geom.outputs["Position"], mp.inputs["Vector"])

    cn = n.new("ShaderNodeTexNoise")
    cn.inputs["Scale"].default_value = 1.5
    cn.inputs["Detail"].default_value = 6.0
    cn.inputs["Roughness"].default_value = 0.60
    l.new(mp.outputs["Vector"], cn.inputs["Vector"])

    nmap = n.new("ShaderNodeMapRange"); nmap.interpolation_type = "SMOOTHSTEP"; nmap.clamp = True
    nmap.inputs["From Min"].default_value = 0.46; nmap.inputs["From Max"].default_value = 0.76
    nmap.inputs["To Min"].default_value = 0.0; nmap.inputs["To Max"].default_value = 0.11
    l.new(cn.outputs["Fac"], nmap.inputs["Value"])

    d_fin = n.new("ShaderNodeMath"); d_fin.operation = "MULTIPLY"
    l.new(exyz.outputs["Value"], d_fin.inputs[0]); l.new(nmap.outputs["Result"], d_fin.inputs[1])
    l.new(d_fin.outputs["Value"], vol.inputs["Density"])
    return mat


# ---------------------------------------------------------------------------
# 5. Polar Open-Pit Mine Terrain + Twin-Rut Spiral Haul Road
# ---------------------------------------------------------------------------
def build_open_pit_terrain():
    radii = []
    for i in range(1, 145):
        radii.append((i / 144.0) * 35.0)
    for i in range(1, 56):
        u = i / 55.0
        radii.append(35.0 + (u ** 1.35) * 95.0)

    n_rings = len(radii)
    n_seg = 320

    verts = [(0.0, 0.0, eval_mine_z_with_road(0.0, 0.0))]
    for r in radii:
        for s in range(n_seg):
            ang = (s / n_seg) * math.tau
            x = r * 1.18 * math.cos(ang)
            y = r * 0.92 * math.sin(ang)
            z = eval_mine_z_with_road(x, y)
            verts.append((x, y, z))

    faces = []
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        faces.append((0, 1 + s, 1 + s_next))
    for ri in range(n_rings - 1):
        base0 = 1 + ri * n_seg
        base1 = 1 + (ri + 1) * n_seg
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            faces.append((base0 + s, base1 + s, base1 + s_next, base0 + s_next))

    mesh = bpy.data.meshes.new("OpenPitPolarMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("OpenPitMineTerrain", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(make_mine_rock_material())
    return obj


def build_haul_road_ruts():
    n_len = 260
    n_wid = 12
    half_w = 2.45
    verts = []
    uvs_per_v = []
    for i in range(n_len + 1):
        s = i / n_len
        p = road_point(s)
        p_next = road_point(min(1.0, s + 0.004))
        p_prev = road_point(max(0.0, s - 0.004))
        tang = (p_next - p_prev).normalized()
        side = Vector((-tang.y, tang.x, 0.0)).normalized()
        for j in range(n_wid + 1):
            u = j / n_wid
            off = (u - 0.5) * 2.0 * half_w
            vx = p.x + side.x * off
            vy = p.y + side.y * off
            rut_dip = -0.032 * (math.exp(-((u - 0.31) / 0.07) ** 2) + math.exp(-((u - 0.69) / 0.07) ** 2))
            vz = eval_mine_z_with_road(vx, vy) + 0.055 + rut_dip
            verts.append((vx, vy, vz))
            uvs_per_v.append((u, s * 18.0))

    faces = []
    stride = n_wid + 1
    for i in range(n_len):
        for j in range(n_wid):
            a = i * stride + j
            faces.append((a, a + 1, a + stride + 1, a + stride))

    mesh = bpy.data.meshes.new("HaulRoadRutsMesh")
    mesh.from_pydata(verts, [], faces)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        poly.use_smooth = True
        for loop_idx in poly.loop_indices:
            v_idx = mesh.loops[loop_idx].vertex_index
            uv_layer.data[loop_idx].uv = uvs_per_v[v_idx]
    mesh.update()

    obj = bpy.data.objects.new("HaulRoadTireRuts", mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(make_haul_road_ruts_material())
    return obj


# ---------------------------------------------------------------------------
# 6. Detailed Autonomous Mining Haul Trucks + Cycles Volumetric Dust Plumes
# ---------------------------------------------------------------------------
MAT_TRUCK_PAINT = make_dusty_truck_paint()
MAT_TRUCK_STEEL = make_simple_pbr("TruckHeavySteel", (0.09, 0.11, 0.14, 1.0), metallic=0.84, roughness=0.36)
MAT_TRUCK_VISOR = make_simple_pbr("TruckSensorGlass", (0.03, 0.05, 0.09, 1.0), metallic=0.12, roughness=0.06, coat=0.95, transmission=0.32)
MAT_TRUCK_TIRE = make_tire_tread_material()
MAT_TRUCK_RIM = make_simple_pbr("TruckRimAlloy", (0.50, 0.53, 0.58, 1.0), metallic=0.90, roughness=0.24)
MAT_ORE_COAL = make_simple_pbr("TruckCoalOre", (0.042, 0.046, 0.056, 1.0), metallic=0.22, roughness=0.74)
MAT_HEADLIGHT = make_simple_pbr("TruckHeadlight", (1.0, 0.94, 0.80, 1.0), emission=(1.0, 0.92, 0.72, 1.0), em_strength=15.0)
MAT_TAILLIGHT = make_simple_pbr("TruckTaillight", (0.95, 0.12, 0.14, 1.0), emission=(1.0, 0.14, 0.14, 1.0), em_strength=9.0)
MAT_AUTO_CYAN = make_simple_pbr("TruckAutoCyan", (0.14, 0.80, 1.0, 1.0), emission=(0.18, 0.84, 1.0, 1.0), em_strength=9.5)
MAT_BEACON_AMB = make_simple_pbr("TruckAmberStrobe", (1.0, 0.65, 0.12, 1.0), emission=(1.0, 0.65, 0.12, 1.0), em_strength=9.5)
MAT_DUST_PLUME = make_dust_plume_material()


def create_haul_truck(name, scale_factor=1.0):
    root = bpy.data.objects.new(name, None)
    scene.collection.objects.link(root)

    def add_box(part_name, loc, dims, mat, rot=(0, 0, 0), parent_obj=root):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = f"{name}_{part_name}"
        o.scale = dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if min(dims) >= 0.09:
            bevel = o.modifiers.new("IndustrialEdgeRadius", "BEVEL")
            bevel.width = min(0.045, min(dims) * 0.12)
            bevel.segments = 2
        o.data.materials.append(mat)
        o.parent = parent_obj
        return o

    def add_cyl(part_name, loc, r, d, mat, rot=(0, 0, 0), segs=24, parent_obj=root):
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=d, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = f"{name}_{part_name}"
        o.data.materials.append(mat)
        for p in o.data.polygons:
            p.use_smooth = True
        o.parent = parent_obj
        return o

    # Chassis, axles, fuel tanks, bumper, front deck & safety handrails
    add_box("ChassisMain", (0.0, 0.1, 0.72), (1.58, 3.75, 0.42), MAT_TRUCK_STEEL)
    add_cyl("FrontAxle", (0.0, 1.32, 0.56), 0.18, 2.05, MAT_TRUCK_STEEL, rot=(0, math.pi * 0.5, 0), segs=14)
    add_cyl("RearAxle", (0.0, -0.96, 0.58), 0.22, 2.15, MAT_TRUCK_STEEL, rot=(0, math.pi * 0.5, 0), segs=14)
    add_box("FuelTankL", (-0.92, 0.18, 0.72), (0.34, 0.96, 0.42), MAT_TRUCK_STEEL)
    add_box("FuelTankR", (0.92, 0.18, 0.72), (0.34, 0.96, 0.42), MAT_TRUCK_STEEL)

    add_box("FrontBumper", (0.0, 2.08, 0.66), (1.96, 0.34, 0.36), MAT_TRUCK_STEEL)
    add_box("FrontDeckBase", (0.0, 1.48, 1.18), (1.92, 1.08, 0.58), MAT_TRUCK_PAINT)
    add_box("RadiatorFrame", (0.0, 2.01, 1.16), (1.16, 0.08, 0.48), MAT_TRUCK_STEEL)
    for sz in [1.02, 1.12, 1.22, 1.32]:
        add_box(f"GrilleSlat_{sz:.2f}", (0.0, 2.05, sz), (1.02, 0.05, 0.035), MAT_TRUCK_RIM)

    # Front deck safety handrails & diagonal boarding ladder
    for rx in (-0.92, 0.0, 0.92):
        add_cyl(f"DeckRailPost_{rx:.1f}", (rx, 1.98, 1.66), 0.025, 0.42, MAT_TRUCK_PAINT, segs=8)
    add_box("DeckRailTop", (0.0, 1.98, 1.86), (1.88, 0.04, 0.04), MAT_TRUCK_PAINT)
    for lz in [0.68, 0.92, 1.16]:
        add_box(f"LadderRung_{lz:.2f}", (0.74, 2.18, lz), (0.38, 0.04, 0.03), MAT_TRUCK_STEEL)

    # Autonomous cab / sensor pod with tinted glass visor & LiDAR dome
    add_box("AutoPodBody", (-0.42, 1.35, 1.62), (0.98, 0.88, 0.38), MAT_TRUCK_STEEL)
    add_box("AutoPodVisor", (-0.42, 1.79, 1.64), (0.88, 0.12, 0.24), MAT_TRUCK_VISOR, rot=(-0.22, 0, 0))
    add_cyl("LidarDome", (-0.42, 1.42, 1.92), 0.15, 0.20, MAT_TRUCK_STEEL, segs=18)
    add_cyl("LidarGlow", (-0.42, 1.42, 1.94), 0.162, 0.06, MAT_AUTO_CYAN, segs=18)
    add_box("CyanStatusStrip", (0.0, 1.98, 1.48), (1.42, 0.07, 0.065), MAT_AUTO_CYAN)

    # Ribbed steel dump bed + canopy visor + hydraulic cylinders + coal ore load
    add_box("BedFloor", (0.0, -0.52, 1.08), (2.18, 2.65, 0.18), MAT_TRUCK_PAINT, rot=(0.07, 0, 0))
    add_box("BedWallL", (-1.08, -0.52, 1.56), (0.14, 2.62, 0.96), MAT_TRUCK_PAINT, rot=(0.07, 0, 0))
    add_box("BedWallR", (1.08, -0.52, 1.56), (0.14, 2.62, 0.96), MAT_TRUCK_PAINT, rot=(0.07, 0, 0))
    add_box("BedFrontWall", (0.0, 0.78, 1.58), (2.22, 0.16, 1.02), MAT_TRUCK_PAINT, rot=(0.14, 0, 0))
    add_box("BedCanopyVisor", (0.0, 1.36, 2.08), (2.24, 1.24, 0.14), MAT_TRUCK_PAINT, rot=(-0.10, 0, 0))
    for ry in [-1.62, -1.04, -0.46, 0.12, 0.68]:
        add_box(f"RibL_{ry:.2f}", (-1.16, ry, 1.54), (0.09, 0.11, 0.92), MAT_TRUCK_STEEL, rot=(0.07, 0, 0))
        add_box(f"RibR_{ry:.2f}", (1.16, ry, 1.54), (0.09, 0.11, 0.92), MAT_TRUCK_STEEL, rot=(0.07, 0, 0))
    for sx in [-0.64, 0.64]:
        add_cyl(f"Hydr_{sx:.1f}", (sx, -0.15, 0.92), 0.08, 0.72, MAT_TRUCK_RIM, rot=(0.35, 0, 0), segs=12)

    for idx_o, (ox, oy, oz, sx, sy, sz) in enumerate([
        (0.0, -0.48, 1.62, 0.96, 1.18, 0.44),
        (-0.35, -0.82, 1.55, 0.58, 0.62, 0.34),
        (0.38, -0.25, 1.58, 0.54, 0.66, 0.36),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(ox, oy, oz))
        ore = bpy.context.active_object
        ore.name = f"{name}_Ore_{idx_o}"
        ore.scale = (sx, sy, sz)
        ore.data.materials.append(MAT_ORE_COAL)
        ore.parent = root

    for sx in [-0.78, 0.78]:
        add_cyl(f"GNSS_{sx:.1f}", (sx, 1.58, 2.26), 0.11, 0.10, MAT_TRUCK_RIM, segs=16)
        add_cyl(f"Strobe_{sx:.1f}", (sx * 1.18, 1.88, 2.18), 0.075, 0.12, MAT_BEACON_AMB, segs=12)

    # 6 Rotating heavy treaded wheels via WheelHub pivots
    wheel_coords = [
        (-1.04, 1.32, 0.56), (1.04, 1.32, 0.56),
        (-1.08, -0.96, 0.58), (1.08, -0.96, 0.58),
        (-0.66, -0.96, 0.58), (0.66, -0.96, 0.58),
    ]
    wheel_hubs = []
    for idx, wc in enumerate(wheel_coords):
        hub = bpy.data.objects.new(f"{name}_WheelHub_{idx}", None)
        hub.location = wc
        scene.collection.objects.link(hub)
        hub.parent = root
        wheel_hubs.append(hub)

        add_cyl(f"Tire_{idx}", (0, 0, 0), 0.57, 0.38, MAT_TRUCK_TIRE, rot=(0, math.pi * 0.5, 0), segs=28, parent_obj=hub)
        add_cyl(f"Rim_{idx}", (0, 0, 0), 0.30, 0.41, MAT_TRUCK_RIM, rot=(0, math.pi * 0.5, 0), segs=18, parent_obj=hub)
        add_cyl(f"Hub_{idx}", (0, 0, 0), 0.15, 0.44, MAT_TRUCK_STEEL, rot=(0, math.pi * 0.5, 0), segs=12, parent_obj=hub)
        # Lug bolts around rim so wheel rotation reads cleanly in motion blur
        for b_i in range(6):
            ang = (b_i / 6.0) * math.tau
            bx_off = 0.21 if wc[0] > 0 else -0.21
            add_cyl(
                f"Lug_{idx}_{b_i}",
                (bx_off, math.cos(ang) * 0.22, math.sin(ang) * 0.22),
                0.032, 0.04, MAT_TRUCK_STEEL, rot=(0, math.pi * 0.5, 0), segs=8, parent_obj=hub
            )

    for sx in [-0.74, 0.74]:
        add_box(f"HeadL_{sx:.1f}", (sx, 2.14, 0.96), (0.28, 0.08, 0.15), MAT_HEADLIGHT)
        add_box(f"TailL_{sx:.1f}", (sx, -1.84, 0.88), (0.30, 0.06, 0.14), MAT_TAILLIGHT)

    spot_data = bpy.data.lights.new(f"{name}_Beam", type="SPOT")
    spot_data.energy = 3200.0
    spot_data.color = (1.0, 0.90, 0.72)
    spot_data.spot_size = math.radians(44.0)
    spot_data.spot_blend = 0.62
    spot_obj = bpy.data.objects.new(f"{name}_BeamObj", spot_data)
    spot_obj.location = (0.0, 2.16, 0.98)
    spot_obj.rotation_euler = (math.radians(82.0), 0.0, 0.0)
    scene.collection.objects.link(spot_obj)
    spot_obj.parent = root

    # Volumetric backlit golden dust puffs
    dust_puffs = []
    for k in range(12):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=1.0, location=(0, -2.0, 0.6))
        puff = bpy.context.active_object
        puff.name = f"{name}_Dust_{k}"
        puff.visible_shadow = False
        for p in puff.data.polygons:
            p.use_smooth = True
        puff.data.materials.append(MAT_DUST_PLUME)
        puff.parent = root
        side_sign = -1.0 if k % 2 == 0 else 1.0
        dust_puffs.append((puff, k / 12.0, side_sign))

    root.scale = (scale_factor, scale_factor, scale_factor)
    return root, wheel_hubs, dust_puffs


# ---------------------------------------------------------------------------
# 7. Detailed Steel-Lattice SDR Spoofer Tower + 1.8Hz Crimson Beacon
# ---------------------------------------------------------------------------
def add_strut(name, p1, p2, radius, mat, parent):
    v1 = Vector(p1)
    v2 = Vector(p2)
    diff = v2 - v1
    length = diff.length
    if length < 1e-4:
        return
    mid = (v1 + v2) * 0.5
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=radius, depth=length, location=mid)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = diff.normalized().to_track_quat("Z", "Y").to_euler()
    o.data.materials.append(mat)
    smooth_shade(o)
    o.parent = parent


def make_fresnel_red_halo_mat():
    mat = bpy.data.materials.new("SpooferPulseHaloMat_Cycles")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()

    out = n.new("ShaderNodeOutputMaterial")
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.12, 0.22, 1.0)
    em.inputs["Strength"].default_value = 4.2

    transp = n.new("ShaderNodeBsdfTransparent")
    mix_s = n.new("ShaderNodeMixShader")

    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.55
    inv_f = n.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    l.new(lw.outputs["Facing"], inv_f.inputs[1])

    p_f = n.new("ShaderNodeMath")
    p_f.operation = "POWER"
    p_f.inputs[1].default_value = 2.6
    l.new(inv_f.outputs["Value"], p_f.inputs[0])

    mul = n.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.55
    l.new(p_f.outputs["Value"], mul.inputs[0])

    l.new(mul.outputs["Value"], mix_s.inputs["Fac"])
    l.new(transp.outputs["BSDF"], mix_s.inputs[1])
    l.new(em.outputs["Emission"], mix_s.inputs[2])
    l.new(mix_s.outputs["Shader"], out.inputs["Surface"])
    return mat, em, mul


def build_spoofer_tower():
    tx, ty = 22.8, 15.0
    tz = eval_mine_z_with_road(tx, ty)
    root = bpy.data.objects.new("SDRSpooferTower", None)
    root.location = (tx, ty, tz)
    scene.collection.objects.link(root)

    mat_concrete = make_simple_pbr("TowerConcrete", (0.20, 0.19, 0.19, 1.0), metallic=0.04, roughness=0.90)
    mat_steel = make_simple_pbr("TowerTrussSteel", (0.16, 0.18, 0.22, 1.0), metallic=0.90, roughness=0.28, coat=0.15)
    mat_dish = make_simple_pbr("TowerDishMetal", (0.62, 0.65, 0.70, 1.0), metallic=0.80, roughness=0.24)
    mat_alert = make_simple_pbr("SpooferBeaconRed", (1.0, 0.10, 0.18, 1.0), emission=(1.0, 0.12, 0.22, 1.0), em_strength=18.0)
    mat_halo, halo_em_node, halo_mul_node = make_fresnel_red_halo_mat()

    # Deeply embedded octagonal concrete pad (down to z=-1.6m, zero floating)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.84, depth=4.2, location=(0, 0, -1.55))
    base = bpy.context.active_object
    base.data.materials.append(mat_concrete)
    base.parent = root

    # Equipment cabin with louver details
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.35, 0.4, 0.95))
    cabin = bpy.context.active_object
    cabin.scale = (1.1, 1.3, 1.1)
    bv = cabin.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.04
    bv.segments = 2
    cabin.data.materials.append(mat_steel)
    cabin.parent = root

    levels = [
        (0.5, 1.18),
        (2.1, 0.94),
        (3.8, 0.72),
        (5.5, 0.52),
        (7.1, 0.36),
        (8.4, 0.24),
    ]
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for li in range(len(levels) - 1):
        z0, r0 = levels[li]
        z1, r1 = levels[li + 1]
        pts0 = [(cx * r0, cy * r0, z0) for cx, cy in corners]
        pts1 = [(cx * r1, cy * r1, z1) for cx, cy in corners]
        for ci in range(4):
            cj = (ci + 1) % 4
            add_strut(f"Leg_{li}_{ci}", pts0[ci], pts1[ci], 0.070, mat_steel, root)
            add_strut(f"Horiz_{li}_{ci}", pts1[ci], pts1[cj], 0.042, mat_steel, root)
            add_strut(f"DiagA_{li}_{ci}", pts0[ci], pts1[cj], 0.032, mat_steel, root)
            add_strut(f"DiagB_{li}_{ci}", pts0[cj], pts1[ci], 0.032, mat_steel, root)

    # Internal climbing ladder
    add_strut("LadderRailL", (-0.12, 0.0, 0.55), (-0.12, 0.0, 7.15), 0.018, mat_steel, root)
    add_strut("LadderRailR", (0.12, 0.0, 0.55), (0.12, 0.0, 7.15), 0.018, mat_steel, root)
    for lz in [0.9 + k * 0.48 for k in range(13)]:
        add_strut(f"LadderStep_{lz:.2f}", (-0.12, 0.0, lz), (0.12, 0.0, lz), 0.012, mat_steel, root)

    # Maintenance platform + safety guardrail ring
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.68, depth=0.12, location=(0, 0, 7.15))
    plat = bpy.context.active_object
    plat.data.materials.append(mat_steel)
    plat.parent = root
    for gi in range(8):
        a0 = (gi / 8.0) * math.tau
        a1 = ((gi + 1) / 8.0) * math.tau
        p0 = (math.cos(a0) * 0.64, math.sin(a0) * 0.64, 7.20)
        p1 = (math.cos(a0) * 0.64, math.sin(a0) * 0.64, 7.75)
        p2 = (math.cos(a1) * 0.64, math.sin(a1) * 0.64, 7.75)
        add_strut(f"PlatPost_{gi}", p0, p1, 0.018, mat_steel, root)
        add_strut(f"PlatRail_{gi}", p1, p2, 0.016, mat_steel, root)

    # Parabolic SDR dish + crimson feed horn
    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=0.68, radius2=0.12, depth=0.32, location=(-0.55, -0.25, 7.65))
    dish = bpy.context.active_object
    dish.rotation_euler = (math.radians(102), math.radians(-18), math.radians(52))
    dish.data.materials.append(mat_dish)
    smooth_shade(dish)
    dish.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.12, location=(-0.72, -0.34, 7.62))
    feed = bpy.context.active_object
    feed.data.materials.append(mat_alert)
    feed.parent = root

    # Apex mast + pulsing 1.8Hz crimson beacon + Fresnel halo
    add_strut("ApexMast", (0, 0, 8.3), (0, 0, 9.2), 0.045, mat_steel, root)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.26, location=(0, 0, 9.20))
    head = bpy.context.active_object
    head.data.materials.append(mat_alert)
    head.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=(0, 0, 9.20))
    halo_obj = bpy.context.active_object
    halo_obj.name = "SpooferPulseHaloObj"
    halo_obj.visible_shadow = False
    smooth_shade(halo_obj)
    halo_obj.data.materials.append(mat_halo)
    halo_obj.parent = root

    pl_data = bpy.data.lights.new("SpooferRedGlow", type="POINT")
    pl_data.energy = 2200.0
    pl_data.color = (1.0, 0.12, 0.22)
    pl_data.shadow_soft_size = 0.65
    pl_obj = bpy.data.objects.new("SpooferRedGlowObj", pl_data)
    pl_obj.location = (0, 0, 9.35)
    scene.collection.objects.link(pl_obj)
    pl_obj.parent = root

    alert_bsdf = mat_alert.node_tree.nodes.get("Principled BSDF")
    return root, Vector((tx, ty, tz + 9.20)), {
        "light": pl_data,
        "halo_obj": halo_obj,
        "halo_em": halo_em_node,
        "halo_mul": halo_mul_node,
        "alert_bsdf": alert_bsdf,
    }


def build_road_lamps():
    mat_pole = make_simple_pbr("LampSteelPole", (0.14, 0.16, 0.19, 1.0), metallic=0.85, roughness=0.35)
    mat_led = make_simple_pbr("LampWarmLED", (1.0, 0.72, 0.30, 1.0), emission=(1.0, 0.72, 0.28, 1.0), em_strength=10.5)
    for k in range(10, 174, 16):
        p = ROAD_SAMPLES[k]
        p_next = ROAD_SAMPLES[min(180, k + 2)]
        tang = (p_next - p).normalized()
        side = Vector((-tang.y, tang.x, 0.0)).normalized()
        base_pos = p + side * 2.35
        base_pos.z = eval_mine_z_with_road(base_pos.x, base_pos.y)

        top_pos = Vector((base_pos.x, base_pos.y, base_pos.z + 2.35))
        arm_tip = top_pos - side * 0.82 + Vector((0, 0, 0.18))

        add_strut(f"LampPole_{k}", base_pos, top_pos, 0.055, mat_pole, None)
        add_strut(f"LampArm_{k}", top_pos, arm_tip, 0.038, mat_pole, None)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(arm_tip.x, arm_tip.y, arm_tip.z + 0.02))
        hood = bpy.context.active_object
        hood.scale = (0.34, 0.22, 0.06)
        hood.data.materials.append(mat_pole)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(arm_tip.x, arm_tip.y, arm_tip.z - 0.02))
        lens = bpy.context.active_object
        lens.scale = (0.28, 0.16, 0.025)
        lens.data.materials.append(mat_led)


def build_mine_details():
    rng = random.Random(20261130)
    rock_mats = [
        make_simple_pbr("BenchRockDark", (0.19, 0.12, 0.085, 1.0), metallic=0.03, roughness=0.91),
        make_simple_pbr("BenchRockIron", (0.34, 0.17, 0.095, 1.0), metallic=0.04, roughness=0.86),
        make_simple_pbr("BenchRockDust", (0.42, 0.27, 0.16, 1.0), metallic=0.02, roughness=0.94),
    ]
    rock_tex = bpy.data.textures.new("BenchRockShapeNoise", type="CLOUDS")
    rock_tex.noise_scale = 0.32
    rock_tex.noise_depth = 2
    placed = 0
    for _ in range(210):
        radius = rng.choice([10.5, 14.5, 18.5, 22.5, 27.5, 35.0, 43.0]) + rng.uniform(-0.65, 0.65)
        ang = rng.uniform(0.0, math.tau)
        x = radius * 1.18 * math.cos(ang)
        y = radius * 0.92 * math.sin(ang)
        z_base = eval_mine_z_base(x, y)
        z_road = eval_mine_z_with_road(x, y)
        if abs(z_road - z_base) > 0.08:
            continue
        size = rng.uniform(0.20, 0.72)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, z_road + size * 0.28))
        rock = bpy.context.active_object
        rock.name = f"BenchRock_{placed:03d}"
        rock.scale = (size * rng.uniform(0.9, 1.6), size * rng.uniform(0.8, 1.35), size * rng.uniform(0.42, 0.88))
        rock.rotation_euler = (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0.0, math.tau))
        rock.data.materials.append(rng.choice(rock_mats))
        disp = rock.modifiers.new("NaturalFracture", "DISPLACE")
        disp.texture = rock_tex
        disp.strength = size * 0.18
        disp.mid_level = 0.50
        placed += 1

    mat_guard = make_simple_pbr("GalvanizedGuardrail", (0.48, 0.52, 0.56, 1.0), metallic=0.86, roughness=0.34)
    mat_reflector = make_simple_pbr(
        "GuardrailAmberReflector", (0.95, 0.40, 0.06, 1.0),
        metallic=0.12, roughness=0.28, emission=(1.0, 0.34, 0.035, 1.0), em_strength=1.8
    )
    for side_sign in (-1.0, 1.0):
        previous_top = None
        for idx, k in enumerate(range(12, 169, 8)):
            p = ROAD_SAMPLES[k]
            p_next = ROAD_SAMPLES[min(180, k + 2)]
            p_prev = ROAD_SAMPLES[max(0, k - 2)]
            tang = (p_next - p_prev).normalized()
            side = Vector((-tang.y, tang.x, 0.0)).normalized()
            base = p + side * side_sign * 2.68
            base.z = eval_mine_z_with_road(base.x, base.y) + 0.03
            top = base + Vector((0.0, 0.0, 0.68))
            add_strut(f"GuardPost_{side_sign:+.0f}_{k}", base, top, 0.040, mat_guard, None)
            if previous_top is not None:
                add_strut(f"GuardBeam_{side_sign:+.0f}_{k}", previous_top, top, 0.052, mat_guard, None)
            if idx % 3 == 0:
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=top)
                ref = bpy.context.active_object
                ref.name = f"GuardReflector_{side_sign:+.0f}_{k}"
                ref.scale = (0.10, 0.10, 0.065)
                ref.data.materials.append(mat_reflector)
            previous_top = top


def build_volumes():
    # Low-lying warm dusk canyon haze inside pit
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 2.0, 1.0))
    box = bpy.context.active_object
    box.name = "ValleySunsetMistBox"
    box.scale = (96.0, 96.0, 22.0)
    box.data.materials.append(make_valley_mist_material())

    # Sunlit distant sunset cloud deck behind north ridge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 128.0, 29.0))
    clouds = bpy.context.active_object
    clouds.name = "SunsetCloudDeckBox"
    clouds.scale = (280.0, 120.0, 16.0)
    clouds.visible_shadow = False
    clouds.data.materials.append(make_distant_cloud_deck_material())
    return box, clouds


# ---------------------------------------------------------------------------
# 8. Sunset Key Sun + Cool Twilight Fill + Compositor
# ---------------------------------------------------------------------------
def setup_lights():
    sun_d = bpy.data.lights.new("SunsetKeySun", type="SUN")
    sun_d.energy = 5.4
    sun_d.color = (1.0, 0.65, 0.30)
    sun_d.angle = math.radians(2.0)
    sun_o = bpy.data.objects.new("SunsetKeySunObj", sun_d)
    sun_o.location = (-42.0, 88.0, 20.0)
    direction = (Vector((0.0, 0.0, -3.0)) - sun_o.location).normalized()
    sun_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun_o)

    fill_d = bpy.data.lights.new("TwilightSkyFill", type="AREA")
    fill_d.energy = 8500.0
    fill_d.color = (0.30, 0.56, 0.98)
    fill_d.shape = "RECTANGLE"
    fill_d.size = 75.0
    fill_d.size_y = 75.0
    fill_o = bpy.data.objects.new("TwilightSkyFillObj", fill_d)
    fill_o.location = (22.0, -34.0, 48.0)
    f_dir = (Vector((0.0, 0.0, -4.0)) - fill_o.location).normalized()
    fill_o.rotation_euler = f_dir.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(fill_o)

    bounce_d = bpy.data.lights.new("PitWarmBounce", type="POINT")
    bounce_d.energy = 3200.0
    bounce_d.color = (1.0, 0.56, 0.24)
    bounce_d.shadow_soft_size = 10.0
    bounce_o = bpy.data.objects.new("PitWarmBounceObj", bounce_d)
    bounce_o.location = (-2.0, 0.0, 3.0)
    scene.collection.objects.link(bounce_o)


def setup_compositor():
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")

    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 0.96
    glare.mix = -0.80
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (1.018, 1.024, 1.040)
    cb.gamma = (1.008, 1.004, 1.000)
    cb.gain = (1.022, 1.000, 0.982)

    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.88
    mask.height = 0.86
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.use_relative = True
    blur.factor_x = 24.0
    blur.factor_y = 24.0

    vig_map = nt.nodes.new("CompositorNodeMapRange")
    vig_map.use_clamp = True
    vig_map.inputs["From Min"].default_value = 0.0
    vig_map.inputs["From Max"].default_value = 1.0
    vig_map.inputs["To Min"].default_value = 0.88
    vig_map.inputs["To Max"].default_value = 1.0

    vig_mix = nt.nodes.new("CompositorNodeMixRGB")
    vig_mix.blend_type = "MULTIPLY"
    vig_mix.inputs["Fac"].default_value = 1.0

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])
    nt.links.new(blur.outputs["Image"], vig_map.inputs["Value"])
    nt.links.new(cb.outputs["Image"], vig_mix.inputs[1])
    nt.links.new(vig_map.outputs["Value"], vig_mix.inputs[2])
    nt.links.new(vig_mix.outputs["Image"], comp.inputs["Image"])


# ---------------------------------------------------------------------------
# 9. Assemble Scene, Bake Exact Per-Frame Motion + 1.8Hz Pulse + Dust Plumes & Render
# ---------------------------------------------------------------------------
terrain = build_open_pit_terrain()
road_ruts = build_haul_road_ruts()
tower_obj, tower_tip, spoofer_rig = build_spoofer_tower()
build_road_lamps()
build_mine_details()
build_volumes()
setup_lights()
setup_compositor()

trucks = [
    (*create_haul_truck("AutoTruck_Lead", scale_factor=1.35), 0.76, 0.96, 1.35),
    (*create_haul_truck("AutoTruck_Mid", scale_factor=1.20), 0.56, 0.74, 1.20),
    (*create_haul_truck("AutoTruck_Front", scale_factor=1.18), 0.42, 0.58, 1.18),
]

cam_data = bpy.data.cameras.new("MineCineCam")
cam_data.lens = 28.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = "HORIZONTAL"
cam_data.clip_start = 0.2
cam_data.clip_end = 500.0
cam_obj = bpy.data.objects.new("MineCineCamObj", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj


def set_linear_fcurves(id_block):
    if id_block and getattr(id_block, "animation_data", None) and id_block.animation_data.action:
        for fc in id_block.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def bake_all_animation():
    """
    Bake camera, trucks, wheel rotations, 1.8Hz beacon pulse, and volumetric dust plumes
    across all 1..720 frames so Cycles motion blur and use_persistent_data work cleanly
    with 0.00px parity to Three.js scene07_antispoof.js.
    """
    prev_pos = [None, None, None]
    cum_dist = [0.0, 0.0, 0.0]

    for f in range(1, TOTAL_FRAMES + 1):
        u = clamp((f - 1) / max(1, TOTAL_FRAMES - 1))
        t_sec = (f - 1) / float(FPS)

        # Camera exact pose
        cam_pos, cam_tgt = eval_camera_pose(u)
        cam_obj.location = cam_pos
        cam_obj.rotation_euler = (cam_tgt - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert("location", frame=f)
        cam_obj.keyframe_insert("rotation_euler", frame=f)

        # Trucks + rotating wheels + volumetric dust plumes
        for t_idx, (truck_obj, wheel_hubs, dust_puffs, s0, s1, sc) in enumerate(trucks):
            s = lerp(s0, s1, u)
            p = road_point(s)
            p_next = road_point(min(1.0, s + 0.008))
            p.z = eval_mine_z_with_road(p.x, p.y)
            truck_obj.location = p
            truck_obj.rotation_euler = (p_next - p).normalized().to_track_quat("Y", "Z").to_euler()
            truck_obj.keyframe_insert("location", frame=f)
            truck_obj.keyframe_insert("rotation_euler", frame=f)

            if prev_pos[t_idx] is not None:
                cum_dist[t_idx] += (p - prev_pos[t_idx]).length
            prev_pos[t_idx] = p.copy()

            wheel_angle = -cum_dist[t_idx] / (0.57 * sc)
            for hub in wheel_hubs:
                hub.rotation_euler = (wheel_angle, 0.0, 0.0)
                hub.keyframe_insert("rotation_euler", frame=f)

            for puff, base_ph, side_sign in dust_puffs:
                age = (base_ph + t_sec * 0.52 + t_idx * 0.27) % 1.0
                y_back = -1.75 - age * 7.8
                x_lat = side_sign * (0.78 + age * 0.85) + 0.26 * math.sin(age * 6.5 + t_sec * 2.0 + t_idx)
                z_lift = 0.48 + (age ** 0.85) * 1.65
                if age < 0.03 or age > 0.97:
                    rad = 0.01
                else:
                    rad = (0.55 + age * 1.45) * (math.sin(age * math.pi) ** 0.45)
                puff.location = (x_lat, y_back, z_lift)
                puff.scale = (rad * 1.15, rad * 1.42, rad * 0.82)
                puff.rotation_euler = (age * 2.1, t_sec * 0.4, side_sign * age * 1.8)
                puff.keyframe_insert("location", frame=f)
                puff.keyframe_insert("scale", frame=f)
                puff.keyframe_insert("rotation_euler", frame=f)

        # 1.8Hz crimson SDR spoofer beacon pulse
        pulse = 0.5 + 0.5 * math.sin(t_sec * math.tau * 1.8)
        sharp_p = pulse * pulse
        spoofer_rig["light"].energy = 1100.0 + 3400.0 * sharp_p
        spoofer_rig["light"].keyframe_insert("energy", frame=f)

        spoofer_rig["halo_obj"].scale = (0.68 + 0.92 * pulse,) * 3
        spoofer_rig["halo_obj"].keyframe_insert("scale", frame=f)

        spoofer_rig["halo_em"].inputs["Strength"].default_value = 2.6 + 4.8 * sharp_p
        spoofer_rig["halo_em"].inputs["Strength"].keyframe_insert("default_value", frame=f)

        spoofer_rig["halo_mul"].inputs[1].default_value = 0.28 + 0.44 * sharp_p
        spoofer_rig["halo_mul"].inputs[1].keyframe_insert("default_value", frame=f)

        if spoofer_rig["alert_bsdf"] and "Emission Strength" in spoofer_rig["alert_bsdf"].inputs:
            spoofer_rig["alert_bsdf"].inputs["Emission Strength"].default_value = 12.0 + 26.0 * sharp_p
            spoofer_rig["alert_bsdf"].inputs["Emission Strength"].keyframe_insert("default_value", frame=f)

    set_linear_fcurves(cam_obj)
    for truck_obj, wheel_hubs, dust_puffs, _, _, _ in trucks:
        set_linear_fcurves(truck_obj)
        for hub in wheel_hubs:
            set_linear_fcurves(hub)
        for puff, _, _ in dust_puffs:
            set_linear_fcurves(puff)


bake_all_animation()

if CFG.frames:
    frame_list = [int(x.strip()) for x in CFG.frames.split(",") if x.strip() and 1 <= int(x.strip()) <= TOTAL_FRAMES]
    target_dir = OUT_DIR
elif CFG.preview:
    frame_list = PREVIEW_FRAMES
    target_dir = os.path.join(OUT_DIR, "_preview")
    os.makedirs(target_dir, exist_ok=True)
else:
    frame_list = list(range(max(1, CFG.start), min(TOTAL_FRAMES, CFG.end) + 1, max(1, CFG.step)))
    target_dir = OUT_DIR

print(
    f"[build_mine_3d_cycles] engine={scene.render.engine} device={cycles.device} "
    f"backend={selected_backend or 'CPU'} gpus={enabled_devices} samples={CFG.samples} "
    f"tower_tip=({tower_tip.x:.2f},{tower_tip.y:.2f},{tower_tip.z:.2f})"
)
print(f"[build_mine_3d_cycles] rendering {len(frame_list)} frame(s) -> {target_dir}")

for idx_i, fnum in enumerate(frame_list, 1):
    out_file = os.path.join(target_dir, f"f{fnum:04d}.jpg")
    if not CFG.preview and not CFG.frames and os.path.exists(out_file) and os.path.getsize(out_file) > 4096:
        continue
    scene.frame_set(fnum)
    scene.render.filepath = out_file
    bpy.ops.render.render(write_still=True)
    if idx_i == 1 or idx_i % 30 == 0 or idx_i == len(frame_list):
        print(f"[build_mine_3d_cycles] progress {idx_i}/{len(frame_list)} -> {out_file}", flush=True)

print("[build_mine_3d_cycles] ALL DONE.")
