#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02-工程中间产物(Workspace)/blender/build_space_3d_cycles.py
Blender 4.2 LTS Cycles CUDA/OptiX GPU Path-Traced Scene Generator (Act 2 & Act 5)
Preserves 100% of world-space camera, trajectory, and single-take timing contracts
with Three.js (scene02_orbit.js, scene05_foursat.js) while upgrading materials,
8K Earth, volumetric Rayleigh atmosphere, volumetric sunset clouds, wet asphalt,
rotating 5-spoke coupe wheels, and Beidou-3 satellite hardware to film-grade Cycles.
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
DEFAULT_ASSETS_DIR = os.path.join(PROJECT_ROOT, "01-输入素材库(Inputs)", "assets")
DEFAULT_RENDERS_DIR = os.path.join(PROJECT_ROOT, "01-输入素材库(Inputs)", "blender_renders")

ASSETS_DIR = DEFAULT_ASSETS_DIR


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Blender 4.2 Cycles Act 2 & Act 5 generator")
    parser.add_argument("--act", default="all", choices=["2", "5", "all"])
    parser.add_argument("--out-dir", default="", help="Output base directory (or act directory)")
    parser.add_argument("--assets-dir", default="", help="Path to texture/HDRI assets directory")
    parser.add_argument("--samples", type=int, default=48, help="Cycles render samples")
    parser.add_argument("--res-scale", type=int, default=100, help="Resolution percentage (e.g. 100)")
    parser.add_argument("--preview", action="store_true", help="Render 4 hero preview frames per act")
    parser.add_argument("--step", type=int, default=1, help="Frame step")
    parser.add_argument("--start", type=int, default=0, help="Optional start frame override")
    parser.add_argument("--end", type=int, default=0, help="Optional end frame override")
    parser.add_argument("--quality", type=int, default=95, help="JPEG quality")
    parser.add_argument("--frames", default="", help="Optional comma-separated explicit frame list")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_bsdf_input(bsdf, names, value):
    for name in (names if isinstance(names, (list, tuple)) else [names]):
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return bsdf.inputs[name]
    return None


def get_bsdf_input(bsdf, names):
    for name in (names if isinstance(names, (list, tuple)) else [names]):
        if name in bsdf.inputs:
            return bsdf.inputs[name]
    return None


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


def set_all_keyframes_bezier(obj):
    if obj and obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def set_all_keyframes_linear(obj):
    if obj and obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def configure_cinema_cycles(
    scene,
    samples=48,
    res_scale=100,
    exposure=-0.10,
    glare_thresh=0.98,
    glare_mix=-0.82,
    vignette_amt=0.11,
    quality=95,
    volume_bounces=0,
):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = res_scale
    scene.render.fps = 30
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = quality
    scene.render.image_settings.color_mode = "RGB"

    # Motion blur (shutter 0.5)
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5
    if hasattr(scene.render, "motion_blur_position"):
        scene.render.motion_blur_position = "CENTER"
    scene.render.use_persistent_data = True

    # GPU OptiX -> CUDA -> CPU detection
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
    cycles.samples = samples
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = 0.045
    cycles.adaptive_min_samples = min(16, max(8, samples // 4))

    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    if hasattr(cycles, "denoising_use_gpu"):
        cycles.denoising_use_gpu = bool(selected_backend)

    cycles.max_bounces = 6
    cycles.diffuse_bounces = 2
    cycles.glossy_bounces = 3
    cycles.transmission_bounces = 4
    cycles.volume_bounces = volume_bounces
    cycles.transparent_max_bounces = 8
    cycles.sample_clamp_direct = 10.0
    cycles.sample_clamp_indirect = 5.0
    if hasattr(cycles, "volume_step_rate"):
        cycles.volume_step_rate = 6.0
    if hasattr(cycles, "volume_max_steps"):
        cycles.volume_max_steps = 48

    print(
        f"[Cycles] device={cycles.device} backend={selected_backend or 'CPU'} "
        f"gpus={enabled_devices} samples={samples} res_scale={res_scale}% noise_threshold=0.045"
    )

    # AgX Medium High Contrast
    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0

    # Subtle cinema compositor: controlled bloom -> Teal-Orange balance -> soft vignette -> fine grain
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")

    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = glare_thresh
    glare.mix = glare_mix
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.998, 1.000, 1.006)
    cb.gamma = (1.000, 1.000, 1.005)
    cb.gain = (1.025, 1.000, 0.968)

    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.88
    mask.height = 0.86
    blur_v = nt.nodes.new("CompositorNodeBlur")
    blur_v.filter_type = "GAUSS"
    blur_v.use_relative = True
    blur_v.factor_x = 26.0
    blur_v.factor_y = 26.0
    nt.links.new(mask.outputs["Mask"], blur_v.inputs["Image"])

    vig_map = nt.nodes.new("CompositorNodeMapRange")
    vig_map.use_clamp = True
    vig_map.inputs["From Min"].default_value = 0.0
    vig_map.inputs["From Max"].default_value = 1.0
    vig_map.inputs["To Min"].default_value = 1.0 - vignette_amt
    vig_map.inputs["To Max"].default_value = 1.0
    nt.links.new(blur_v.outputs["Image"], vig_map.inputs["Value"])

    vig_mul = nt.nodes.new("CompositorNodeMixRGB")
    vig_mul.blend_type = "MULTIPLY"
    vig_mul.inputs["Fac"].default_value = 1.0
    nt.links.new(cb.outputs["Image"], vig_mul.inputs[1])
    nt.links.new(vig_map.outputs["Value"], vig_mul.inputs[2])

    tex_grain = bpy.data.textures.new("CinemaFilmGrain", type="NOISE")
    tex_node = nt.nodes.new("CompositorNodeTexture")
    tex_node.texture = tex_grain

    grain_mix = nt.nodes.new("CompositorNodeMixRGB")
    grain_mix.blend_type = "OVERLAY"
    grain_mix.inputs["Fac"].default_value = 0.016
    nt.links.new(vig_mul.outputs["Image"], grain_mix.inputs[1])
    nt.links.new(tex_node.outputs["Color"], grain_mix.inputs[2])

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(grain_mix.outputs["Image"], comp.inputs["Image"])


def find_optional_asset(*candidates):
    for fn in candidates:
        p = os.path.join(ASSETS_DIR, fn)
        if os.path.exists(p):
            return p
    return None


def load_image_candidates(candidates, colorspace="sRGB"):
    path = find_optional_asset(*candidates)
    if not path:
        raise FileNotFoundError(f"Missing texture asset (tried {candidates}) in {ASSETS_DIR}")
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img, path


def smooth_shade(obj, split_deg=None):
    if obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if split_deg is not None:
            es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
            es.use_edge_angle = True
            es.split_angle = math.radians(split_deg)


def add_uv_sphere(name, radius, segs=192, rings=96, location=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    smooth_shade(obj)
    return obj


def build_earth_system(sun_dir_vec, radius=28.0, center=(0.0, 0.0, -29.0), name_prefix="Earth"):
    """
    8K NASA Earth + Cycles Physical Anisotropic Ocean Sun Glint + Cloud Occluded Night City Lights
    + Double-Shell Volumetric Rayleigh Blue Atmosphere Scattering.
    """
    sun_u = sun_dir_vec.normalized()
    root = bpy.data.objects.new(f"{name_prefix}_Root", None)
    bpy.context.collection.objects.link(root)
    root.location = center

    # 1. 8K Earth Surface (224x112 smooth sphere)
    earth = add_uv_sphere(f"{name_prefix}_Surface", radius, segs=224, rings=112, location=(0, 0, 0))
    earth.parent = root

    mat_e = bpy.data.materials.new(f"{name_prefix}_SurfaceMat")
    mat_e.use_nodes = True
    nt = mat_e.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Metallic", 0.0)
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], 0.88)
    set_bsdf_input(bsdf, "Coat Weight", 0.22)
    set_bsdf_input(bsdf, "Coat Roughness", 0.09)
    set_bsdf_input(bsdf, "Anisotropic Rotation", 0.25)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    day_img = nt.nodes.new("ShaderNodeTexImage")
    day_img.image, _ = load_image_candidates(["earth_day_8k.jpg", "earth_day_4k.jpg"], "sRGB")
    night_img = nt.nodes.new("ShaderNodeTexImage")
    night_img.image, _ = load_image_candidates(["earth_night_8k.jpg", "earth_night_4k.jpg"], "sRGB")
    spec_img = nt.nodes.new("ShaderNodeTexImage")
    spec_img.image, _ = load_image_candidates(["earth_specular_8k.tif", "earth_specular_4k.jpg"], "Non-Color")
    norm_img = nt.nodes.new("ShaderNodeTexImage")
    norm_img.image, _ = load_image_candidates(["earth_normal_8k.tif", "earth_normal_4k.jpg"], "Non-Color")
    cloud_occ_img = nt.nodes.new("ShaderNodeTexImage")
    cloud_tex_loaded, cloud_path = load_image_candidates(
        ["earth_clouds_8k.jpg", "earth_clouds_4k.png"],
        "Non-Color",
    )
    cloud_occ_img.image = cloud_tex_loaded

    for tn in (day_img, night_img, spec_img, norm_img, cloud_occ_img):
        nt.links.new(tc.outputs["UV"], tn.inputs["Vector"])

    # Natural NASA ocean blue + land albedo
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.22
    hsv.inputs["Value"].default_value = 1.08
    nt.links.new(day_img.outputs["Color"], hsv.inputs["Color"])

    # Specular mask -> float
    spec_bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(spec_img.outputs["Color"], spec_bw.inputs["Color"])

    # Ocean vs Land roughness (ocean 0.13 for crisp anisotropic glint, land 0.88)
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    rough_map.inputs["To Min"].default_value = 0.88
    rough_map.inputs["To Max"].default_value = 0.13
    nt.links.new(spec_bw.outputs["Val"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Anisotropic ocean sun glint (0.42 on ocean, 0.0 on land)
    aniso_map = nt.nodes.new("ShaderNodeMapRange")
    aniso_map.clamp = True
    aniso_map.inputs["From Min"].default_value = 0.0
    aniso_map.inputs["From Max"].default_value = 1.0
    aniso_map.inputs["To Min"].default_value = 0.0
    aniso_map.inputs["To Max"].default_value = 0.42
    nt.links.new(spec_bw.outputs["Val"], aniso_map.inputs["Value"])
    aniso_in = get_bsdf_input(bsdf, ["Anisotropic", "Anisotropic IOR Level"])
    if aniso_in:
        nt.links.new(aniso_map.outputs["Result"], aniso_in)

    # 8K terrain relief normal + micro ocean wave sparkle bump
    norm_node = nt.nodes.new("ShaderNodeNormalMap")
    norm_node.inputs["Strength"].default_value = 0.72
    nt.links.new(norm_img.outputs["Color"], norm_node.inputs["Color"])

    wave_noise = nt.nodes.new("ShaderNodeTexNoise")
    wave_noise.inputs["Scale"].default_value = 620.0
    wave_noise.inputs["Detail"].default_value = 5.0
    wave_noise.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Object"], wave_noise.inputs["Vector"])

    wave_mul = nt.nodes.new("ShaderNodeMath")
    wave_mul.operation = "MULTIPLY"
    nt.links.new(wave_noise.outputs["Fac"], wave_mul.inputs[0])
    nt.links.new(spec_bw.outputs["Val"], wave_mul.inputs[1])

    wave_bump = nt.nodes.new("ShaderNodeBump")
    wave_bump.inputs["Strength"].default_value = 0.08
    wave_bump.inputs["Distance"].default_value = 0.014
    nt.links.new(wave_mul.outputs["Value"], wave_bump.inputs["Height"])
    nt.links.new(norm_node.outputs["Normal"], wave_bump.inputs["Normal"])
    nt.links.new(wave_bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Sun illumination dot(N, sun_u)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    dot_sun = nt.nodes.new("ShaderNodeVectorMath")
    dot_sun.operation = "DOT_PRODUCT"
    dot_sun.inputs[1].default_value = tuple(sun_u)
    nt.links.new(geom.outputs["Normal"], dot_sun.inputs[0])

    day_mask = nt.nodes.new("ShaderNodeMapRange")
    day_mask.interpolation_type = "SMOOTHSTEP"
    day_mask.clamp = True
    day_mask.inputs["From Min"].default_value = -0.03
    day_mask.inputs["From Max"].default_value = 0.08
    nt.links.new(dot_sun.outputs["Value"], day_mask.inputs["Value"])

    mix_day_base, f_db, a_db, b_db, res_db = make_mix_rgba(nt.nodes, "MIX")
    a_db.default_value = (0.008, 0.020, 0.058, 1.0)
    nt.links.new(day_mask.outputs["Result"], f_db)
    nt.links.new(hsv.outputs["Color"], b_db)
    nt.links.new(res_db, bsdf.inputs["Base Color"])

    # Strict night-side masking for Specular & Coat so space background never washes out night oceans
    spec_day = nt.nodes.new("ShaderNodeMath")
    spec_day.operation = "MULTIPLY"
    spec_day.inputs[1].default_value = 0.88
    nt.links.new(day_mask.outputs["Result"], spec_day.inputs[0])
    spec_in = get_bsdf_input(bsdf, ["Specular IOR Level", "Specular"])
    if spec_in:
        nt.links.new(spec_day.outputs["Value"], spec_in)

    coat_day_m = nt.nodes.new("ShaderNodeMath")
    coat_day_m.operation = "MULTIPLY"
    nt.links.new(day_mask.outputs["Result"], coat_day_m.inputs[0])
    nt.links.new(spec_bw.outputs["Val"], coat_day_m.inputs[1])
    coat_day = nt.nodes.new("ShaderNodeMath")
    coat_day.operation = "MULTIPLY"
    coat_day.inputs[1].default_value = 0.24
    nt.links.new(coat_day_m.outputs["Value"], coat_day.inputs[0])
    coat_in = get_bsdf_input(bsdf, "Coat Weight")
    if coat_in:
        nt.links.new(coat_day.outputs["Value"], coat_in)

    # Night city lights strictly on shadowed hemisphere, attenuated realistically by 8K clouds
    night_mask = nt.nodes.new("ShaderNodeMapRange")
    night_mask.interpolation_type = "SMOOTHSTEP"
    night_mask.clamp = True
    night_mask.inputs["From Min"].default_value = -0.02
    night_mask.inputs["From Max"].default_value = -0.15
    nt.links.new(dot_sun.outputs["Value"], night_mask.inputs["Value"])

    c_occ_bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(cloud_occ_img.outputs["Color"], c_occ_bw.inputs["Color"])
    c_occ_clear = nt.nodes.new("ShaderNodeMapRange")
    c_occ_clear.clamp = True
    c_occ_clear.inputs["From Min"].default_value = 0.20
    c_occ_clear.inputs["From Max"].default_value = 0.88
    c_occ_clear.inputs["To Min"].default_value = 1.0
    c_occ_clear.inputs["To Max"].default_value = 0.28
    nt.links.new(c_occ_bw.outputs["Val"], c_occ_clear.inputs["Value"])

    city_tint, f_ct, a_ct, b_ct, res_ct = make_mix_rgba(nt.nodes, "MULTIPLY")
    f_ct.default_value = 1.0
    b_ct.default_value = (1.0, 0.72, 0.26, 1.0)
    nt.links.new(night_img.outputs["Color"], a_ct)

    city_vis = nt.nodes.new("ShaderNodeMath")
    city_vis.operation = "MULTIPLY"
    nt.links.new(night_mask.outputs["Result"], city_vis.inputs[0])
    nt.links.new(c_occ_clear.outputs["Result"], city_vis.inputs[1])

    city_str = nt.nodes.new("ShaderNodeMath")
    city_str.operation = "MULTIPLY"
    city_str.inputs[1].default_value = 8.4
    nt.links.new(city_vis.outputs["Value"], city_str.inputs[0])

    city_scaled = nt.nodes.new("ShaderNodeVectorMath")
    city_scaled.operation = "SCALE"
    nt.links.new(res_ct, city_scaled.inputs[0])
    nt.links.new(city_str.outputs["Value"], city_scaled.inputs["Scale"])

    # Subtle twilight terminator glow & deep moonlit night ocean floor (never pure dead black)
    term_abs = nt.nodes.new("ShaderNodeMath")
    term_abs.operation = "ABSOLUTE"
    nt.links.new(dot_sun.outputs["Value"], term_abs.inputs[0])

    term_band = nt.nodes.new("ShaderNodeMapRange")
    term_band.interpolation_type = "SMOOTHSTEP"
    term_band.clamp = True
    term_band.inputs["From Min"].default_value = 0.0
    term_band.inputs["From Max"].default_value = 0.05
    term_band.inputs["To Min"].default_value = 1.0
    term_band.inputs["To Max"].default_value = 0.0
    nt.links.new(term_abs.outputs["Value"], term_band.inputs["Value"])

    term_glow = nt.nodes.new("ShaderNodeVectorMath")
    term_glow.operation = "SCALE"
    term_glow.inputs[0].default_value = (0.032, 0.012, 0.003)
    nt.links.new(term_band.outputs["Result"], term_glow.inputs["Scale"])

    night_base = nt.nodes.new("ShaderNodeVectorMath")
    night_base.operation = "SCALE"
    night_base.inputs[0].default_value = (0.022, 0.052, 0.138)
    nt.links.new(night_mask.outputs["Result"], night_base.inputs["Scale"])

    day_ambient = nt.nodes.new("ShaderNodeVectorMath")
    day_ambient.operation = "SCALE"
    nt.links.new(hsv.outputs["Color"], day_ambient.inputs[0])
    day_amb_s = nt.nodes.new("ShaderNodeMath")
    day_amb_s.operation = "MULTIPLY"
    day_amb_s.inputs[1].default_value = 0.025
    nt.links.new(day_mask.outputs["Result"], day_amb_s.inputs[0])
    nt.links.new(day_amb_s.outputs["Value"], day_ambient.inputs["Scale"])

    add1 = nt.nodes.new("ShaderNodeVectorMath"); add1.operation = "ADD"
    nt.links.new(city_scaled.outputs["Vector"], add1.inputs[0])
    nt.links.new(night_base.outputs["Vector"], add1.inputs[1])

    add2 = nt.nodes.new("ShaderNodeVectorMath"); add2.operation = "ADD"
    nt.links.new(add1.outputs["Vector"], add2.inputs[0])
    nt.links.new(term_glow.outputs["Vector"], add2.inputs[1])

    add3 = nt.nodes.new("ShaderNodeVectorMath"); add3.operation = "ADD"
    nt.links.new(add2.outputs["Vector"], add3.inputs[0])
    nt.links.new(day_ambient.outputs["Vector"], add3.inputs[1])

    em_col = get_bsdf_input(bsdf, ["Emission Color", "Emission"])
    if em_col:
        nt.links.new(add3.outputs["Vector"], em_col)
    set_bsdf_input(bsdf, "Emission Strength", 1.0)
    earth.data.materials.append(mat_e)

    # 2. 8K Cloud Layer with raking sunlight bump relief (R * 1.0045)
    clouds = add_uv_sphere(f"{name_prefix}_Clouds", radius * 1.0045, segs=224, rings=112, location=(0, 0, 0))
    clouds.parent = root
    mat_c = bpy.data.materials.new(f"{name_prefix}_CloudsMat")
    mat_c.use_nodes = True
    ntc = mat_c.node_tree
    ntc.nodes.clear()
    out_c = ntc.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = ntc.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf_c, "Roughness", 0.88)
    set_bsdf_input(bsdf_c, ["Specular IOR Level", "Specular"], 0.04)
    set_bsdf_input(bsdf_c, "Subsurface Weight", 0.0)
    ntc.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])

    gc_c = ntc.nodes.new("ShaderNodeNewGeometry")
    dot_c = ntc.nodes.new("ShaderNodeVectorMath")
    dot_c.operation = "DOT_PRODUCT"
    dot_c.inputs[1].default_value = tuple(sun_u)
    ntc.links.new(gc_c.outputs["Normal"], dot_c.inputs[0])

    c_day = ntc.nodes.new("ShaderNodeMapRange")
    c_day.interpolation_type = "SMOOTHSTEP"
    c_day.clamp = True
    c_day.inputs["From Min"].default_value = -0.04
    c_day.inputs["From Max"].default_value = 0.12
    ntc.links.new(dot_c.outputs["Value"], c_day.inputs["Value"])

    c_col, f_cc, a_cc, b_cc, res_cc = make_mix_rgba(ntc.nodes, "MIX")
    a_cc.default_value = (0.015, 0.036, 0.095, 1.0)
    b_cc.default_value = (0.97, 0.98, 1.0, 1.0)
    ntc.links.new(c_day.outputs["Result"], f_cc)
    ntc.links.new(res_cc, bsdf_c.inputs["Base Color"])

    tc_c = ntc.nodes.new("ShaderNodeTexCoord")
    img_c = ntc.nodes.new("ShaderNodeTexImage")
    img_c.image = cloud_tex_loaded
    ntc.links.new(tc_c.outputs["UV"], img_c.inputs["Vector"])

    # JPG uses luminance RGBToBW; PNG fallback uses Alpha
    if cloud_path.lower().endswith(".png"):
        cloud_density_out = img_c.outputs["Alpha"]
    else:
        c_bw = ntc.nodes.new("ShaderNodeRGBToBW")
        ntc.links.new(img_c.outputs["Color"], c_bw.inputs["Color"])
        cloud_density_out = c_bw.outputs["Val"]

    c_alpha = ntc.nodes.new("ShaderNodeMapRange")
    c_alpha.clamp = True
    c_alpha.inputs["From Min"].default_value = 0.14
    c_alpha.inputs["From Max"].default_value = 0.84
    c_alpha.inputs["To Min"].default_value = 0.0
    c_alpha.inputs["To Max"].default_value = 0.86
    ntc.links.new(cloud_density_out, c_alpha.inputs["Value"])
    ntc.links.new(c_alpha.outputs["Result"], bsdf_c.inputs["Alpha"])

    c_bump = ntc.nodes.new("ShaderNodeBump")
    c_bump.inputs["Strength"].default_value = 0.28
    c_bump.inputs["Distance"].default_value = 0.04
    ntc.links.new(cloud_density_out, c_bump.inputs["Height"])
    ntc.links.new(c_bump.outputs["Normal"], bsdf_c.inputs["Normal"])
    clouds.data.materials.append(mat_c)

    # 3. Double-Shell Volumetric Rayleigh Blue Atmosphere Scattering
    def add_volumetric_atmo(tag, rad_inner, rad_outer, density_peak, decay_rate, aniso, col_day, col_term):
        sh = add_uv_sphere(f"{name_prefix}_Atmo_{tag}", rad_outer, segs=192, rings=96, location=(0, 0, 0))
        sh.parent = root
        # Critical: atmosphere must NOT cast shadow onto the sunlit Earth ocean below!
        sh.visible_shadow = False

        mat_a = bpy.data.materials.new(f"{name_prefix}_AtmoVolMat_{tag}")
        mat_a.use_nodes = True
        nta = mat_a.node_tree
        nta.nodes.clear()
        out_a = nta.nodes.new("ShaderNodeOutputMaterial")
        vol_sc = nta.nodes.new("ShaderNodeVolumeScatter")
        vol_sc.inputs["Anisotropy"].default_value = aniso
        nta.links.new(vol_sc.outputs["Volume"], out_a.inputs["Volume"])

        tc_a = nta.nodes.new("ShaderNodeTexCoord")
        rad_len = nta.nodes.new("ShaderNodeVectorMath")
        rad_len.operation = "LENGTH"
        nta.links.new(tc_a.outputs["Object"], rad_len.inputs[0])

        # h_norm = clamp((r - rad_inner) / (rad_outer - rad_inner), 0, 1)
        h_map = nta.nodes.new("ShaderNodeMapRange")
        h_map.clamp = True
        h_map.inputs["From Min"].default_value = rad_inner
        h_map.inputs["From Max"].default_value = rad_outer
        h_map.inputs["To Min"].default_value = 0.0
        h_map.inputs["To Max"].default_value = 1.0
        nta.links.new(rad_len.outputs["Value"], h_map.inputs["Value"])

        # Exponential Rayleigh density decay + smooth outer feathering to exact 0.0
        exp_arg = nta.nodes.new("ShaderNodeMath")
        exp_arg.operation = "MULTIPLY"
        exp_arg.inputs[1].default_value = -decay_rate
        nta.links.new(h_map.outputs["Result"], exp_arg.inputs[0])

        exp_val = nta.nodes.new("ShaderNodeMath")
        exp_val.operation = "EXPONENT"
        nta.links.new(exp_arg.outputs["Value"], exp_val.inputs[0])

        outer_fade = nta.nodes.new("ShaderNodeMapRange")
        outer_fade.interpolation_type = "SMOOTHSTEP"
        outer_fade.clamp = True
        outer_fade.inputs["From Min"].default_value = 0.55
        outer_fade.inputs["From Max"].default_value = 1.0
        outer_fade.inputs["To Min"].default_value = 1.0
        outer_fade.inputs["To Max"].default_value = 0.0
        nta.links.new(h_map.outputs["Result"], outer_fade.inputs["Value"])

        # Sun direction modulation in object space (matching sun_u)
        pos_norm = nta.nodes.new("ShaderNodeVectorMath")
        pos_norm.operation = "NORMALIZE"
        nta.links.new(tc_a.outputs["Object"], pos_norm.inputs[0])

        dot_sa = nta.nodes.new("ShaderNodeVectorMath")
        dot_sa.operation = "DOT_PRODUCT"
        dot_sa.inputs[1].default_value = tuple(sun_u)
        nta.links.new(pos_norm.outputs["Vector"], dot_sa.inputs[0])

        sun_mod = nta.nodes.new("ShaderNodeMapRange")
        sun_mod.interpolation_type = "SMOOTHSTEP"
        sun_mod.clamp = True
        sun_mod.inputs["From Min"].default_value = -0.22
        sun_mod.inputs["From Max"].default_value = 0.45
        sun_mod.inputs["To Min"].default_value = 0.22
        sun_mod.inputs["To Max"].default_value = 1.0
        nta.links.new(dot_sa.outputs["Value"], sun_mod.inputs["Value"])

        # Rayleigh blue-to-terminator tint
        col_mix, f_cm, a_cm, b_cm, res_cm = make_mix_rgba(nta.nodes, "MIX")
        a_cm.default_value = (*col_term, 1.0)
        b_cm.default_value = (*col_day, 1.0)
        nta.links.new(sun_mod.outputs["Result"], f_cm)
        nta.links.new(res_cm, vol_sc.inputs["Color"])

        d1 = nta.nodes.new("ShaderNodeMath"); d1.operation = "MULTIPLY"
        nta.links.new(exp_val.outputs["Value"], d1.inputs[0])
        nta.links.new(outer_fade.outputs["Result"], d1.inputs[1])

        d2 = nta.nodes.new("ShaderNodeMath"); d2.operation = "MULTIPLY"
        nta.links.new(d1.outputs["Value"], d2.inputs[0])
        nta.links.new(sun_mod.outputs["Result"], d2.inputs[1])

        d3 = nta.nodes.new("ShaderNodeMath"); d3.operation = "MULTIPLY"
        d3.inputs[1].default_value = density_peak
        nta.links.new(d2.outputs["Value"], d3.inputs[0])
        nta.links.new(d3.outputs["Value"], vol_sc.inputs["Density"])

        sh.data.materials.append(mat_a)
        return sh

    atmo_in = add_volumetric_atmo(
        "Inner",
        rad_inner=radius * 0.996,
        rad_outer=radius * 1.026,
        density_peak=0.16,
        decay_rate=3.2,
        aniso=0.62,
        col_day=(0.24, 0.66, 1.0),
        col_term=(0.56, 0.62, 0.96),
    )
    atmo_out = add_volumetric_atmo(
        "Outer",
        rad_inner=radius * 1.016,
        rad_outer=radius * 1.064,
        density_peak=0.052,
        decay_rate=2.8,
        aniso=0.72,
        col_day=(0.16, 0.52, 1.0),
        col_term=(0.34, 0.54, 0.98),
    )
    return root, earth, clouds, atmo_in, atmo_out


def make_gold_mli_material():
    """Cycles micro-crinkled Kapton gold MLI with multi-octave creases & anisotropic sheen."""
    mat = bpy.data.materials.new("BDS3_GoldMLI_Cycles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Base Color", (0.94, 0.64, 0.18, 1.0))
    set_bsdf_input(bsdf, "Metallic", 0.88)
    set_bsdf_input(bsdf, "Coat Weight", 0.25)
    set_bsdf_input(bsdf, "Coat Roughness", 0.15)
    set_bsdf_input(bsdf, ["Anisotropic", "Anisotropic IOR Level"], 0.28)
    set_bsdf_input(bsdf, "Sheen Weight", 0.14)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 22.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 48.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.74
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    mix_h = nt.nodes.new("ShaderNodeMath")
    mix_h.operation = "ADD"
    nt.links.new(vor.outputs["Distance"], mix_h.inputs[0])
    nt.links.new(noise.outputs["Fac"], mix_h.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.68
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(mix_h.outputs["Value"], bump.inputs["Height"])

    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 220.0
    fine.inputs["Detail"].default_value = 5.0
    fine.inputs["Roughness"].default_value = 0.64
    nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])

    fine_bump = nt.nodes.new("ShaderNodeBump")
    fine_bump.inputs["Strength"].default_value = 0.24
    fine_bump.inputs["Distance"].default_value = 0.004
    nt.links.new(fine.outputs["Fac"], fine_bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], fine_bump.inputs["Normal"])
    nt.links.new(fine_bump.outputs["Normal"], bsdf.inputs["Normal"])

    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.clamp = True
    rough.inputs["To Min"].default_value = 0.16
    rough.inputs["To Max"].default_value = 0.32
    nt.links.new(noise.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def make_solar_panel_material():
    """Monocrystalline silicon solar wafer grid with silver interconnects and clearcoat cover glass."""
    mat = bpy.data.materials.new("BDS3_SolarSilicon_Cycles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Metallic", 0.62)
    set_bsdf_input(bsdf, "Coat Weight", 0.94)
    set_bsdf_input(bsdf, "Coat Roughness", 0.04)
    set_bsdf_input(bsdf, "Coat IOR", 1.52)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 24.0
    brick.inputs["Mortar Size"].default_value = 0.016
    brick.inputs["Mortar Smooth"].default_value = 0.025
    brick.inputs["Color1"].default_value = (0.012, 0.056, 0.24, 1.0)
    brick.inputs["Color2"].default_value = (0.024, 0.105, 0.38, 1.0)
    brick.inputs["Mortar"].default_value = (0.62, 0.72, 0.84, 1.0)
    brick.inputs["Brick Width"].default_value = 0.52
    brick.inputs["Row Height"].default_value = 0.20
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])

    cell_bump = nt.nodes.new("ShaderNodeBump")
    cell_bump.inputs["Strength"].default_value = 0.26
    cell_bump.inputs["Distance"].default_value = 0.004
    nt.links.new(brick.outputs["Fac"], cell_bump.inputs["Height"])
    nt.links.new(cell_bump.outputs["Normal"], bsdf.inputs["Normal"])

    micro = nt.nodes.new("ShaderNodeTexNoise")
    micro.inputs["Scale"].default_value = 180.0
    micro.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], micro.inputs["Vector"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.clamp = True
    rough.inputs["To Min"].default_value = 0.12
    rough.inputs["To Max"].default_value = 0.22
    nt.links.new(micro.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])

    em = get_bsdf_input(bsdf, ["Emission Color", "Emission"])
    if em:
        nt.links.new(brick.outputs["Color"], em)
    set_bsdf_input(bsdf, "Emission Strength", 0.03)
    return mat


def make_pbr_metal(name, color, rough=0.26, metal=0.88, coat=0.25, aniso=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Base Color", color)
    set_bsdf_input(bsdf, "Metallic", metal)
    set_bsdf_input(bsdf, "Roughness", rough)
    set_bsdf_input(bsdf, "Coat Weight", coat)
    if aniso > 0.0:
        set_bsdf_input(bsdf, ["Anisotropic", "Anisotropic IOR Level"], aniso)
    return mat


def make_emissive_material(name, color, strength=4.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def add_helical_coil(name, parent, center_xy, z_top, z_bot, radius, turns, wire_radius, mat):
    curve_data = bpy.data.curves.new(name, type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_radius
    curve_data.bevel_resolution = 3
    spline = curve_data.splines.new("POLY")
    steps = int(turns * 16)
    spline.points.add(steps)
    cx, cy = center_xy
    for i in range(steps + 1):
        u = i / float(steps)
        ang = u * turns * math.tau
        px = cx + math.cos(ang) * radius
        py = cy + math.sin(ang) * radius
        pz = z_top + u * (z_bot - z_top)
        spline.points[i].co = (px, py, pz, 1.0)
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    return obj


def build_beidou_satellite_boxbus(name="BDS3_Hero", scale=1.0, detailed=True):
    """
    CAST/SECM Beidou-3 MEO Box-Bus Navigation Satellite:
    - Bevelled titanium-aluminum truss frame + micro-crinkled gold MLI blankets
    - High-gain helical L-band phased array with cup reflectors & spiral coils
    - Dual 3-panel silicon solar wings with silver busbars & bevelled aluminum frames
    """
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    mat_gold = make_gold_mli_material()
    mat_solar = make_solar_panel_material()
    mat_alu = make_pbr_metal("BDS3_AluFrame", (0.80, 0.84, 0.90, 1.0), 0.22, 0.95, 0.30, aniso=0.35)
    mat_dark = make_pbr_metal("BDS3_Carbon", (0.11, 0.14, 0.21, 1.0), 0.32, 0.74, 0.22)
    mat_copper = make_pbr_metal("BDS3_HelixGold", (0.94, 0.72, 0.24, 1.0), 0.16, 0.98, 0.25)
    mat_cyan = make_emissive_material("BDS3_NavBeacon", (0.24, 0.86, 1.0), strength=4.2)
    mat_busbar = make_pbr_metal("BDS3_SolarBusbar", (0.58, 0.68, 0.82, 1.0), 0.20, 0.88, 0.25)

    def add_p(obj, mat, split_deg=30, bevel_w=0.0):
        obj.parent = root
        obj.data.materials.append(mat)
        if bevel_w > 0.0:
            bv = obj.modifiers.new("Bevel", "BEVEL")
            bv.width = bevel_w
            bv.segments = 2
        smooth_shade(obj, split_deg=split_deg)
        return obj

    # 1. Gold MLI Main Box Bus
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    bus = bpy.context.active_object
    bus.scale = (1.18, 1.12, 1.42)
    add_p(bus, mat_gold, split_deg=28, bevel_w=0.05)

    # Bevelled metallic structural corner rails & top/bottom collars
    for sx in (-0.60, 0.60):
        for sy in (-0.57, 0.57):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 0))
            rail = bpy.context.active_object
            rail.scale = (0.068, 0.068, 1.48)
            add_p(rail, mat_alu, split_deg=25, bevel_w=0.01)
    for sz in (-0.72, 0.72):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, sz))
        cap = bpy.context.active_object
        cap.scale = (1.27, 1.21, 0.075)
        add_p(cap, mat_alu, split_deg=25, bevel_w=0.012)

    if detailed:
        for sy in (-0.58, 0.58):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, sy, 0.05))
            rad = bpy.context.active_object
            rad.scale = (0.76, 0.06, 0.86)
            add_p(rad, mat_dark, split_deg=25, bevel_w=0.008)
            for rz in (-0.28, -0.06, 0.16, 0.36):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, sy * 1.07, rz))
                louv = bpy.context.active_object
                louv.scale = (0.68, 0.03, 0.04)
                add_p(louv, mat_alu, split_deg=25)

        # Top Ka-band parabolic ISL dish + feed tripod
        bpy.ops.mesh.primitive_cone_add(
            vertices=36, radius1=0.39, radius2=0.09, depth=0.13,
            location=(0.30, 0.22, 0.92), rotation=(0.28, 0.42, 0)
        )
        add_p(bpy.context.active_object, mat_alu, split_deg=35)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=14, radius=0.025, depth=0.38,
            location=(0.40, 0.29, 1.06), rotation=(0.28, 0.42, 0)
        )
        add_p(bpy.context.active_object, mat_gold, split_deg=35)

        # Dual Star Trackers
        for sx in (-0.34, -0.10):
            bpy.ops.mesh.primitive_cone_add(
                vertices=20, radius1=0.07, radius2=0.14, depth=0.22,
                location=(sx, -0.24, 0.86), rotation=(-0.3, -0.2, 0)
            )
            add_p(bpy.context.active_object, mat_dark, split_deg=30)

        # MLI seams, fasteners & harness
        for sx in (-0.612, 0.612):
            for sy in (-0.34, 0.0, 0.34):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 0.0))
                seam = bpy.context.active_object
                seam.scale = (0.018, 0.020, 1.14)
                add_p(seam, mat_alu, split_deg=25)
            for sz in (-0.52, 0.52):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 0.0, sz))
                seam = bpy.context.active_object
                seam.scale = (0.018, 0.98, 0.020)
                add_p(seam, mat_alu, split_deg=25)
            for sy in (-0.45, 0.45):
                for sz in (-0.58, 0.58):
                    bpy.ops.mesh.primitive_cylinder_add(
                        vertices=12, radius=0.030, depth=0.024,
                        location=(sx * 1.012, sy, sz), rotation=(0, math.pi * 0.5, 0)
                    )
                    add_p(bpy.context.active_object, mat_alu, split_deg=25)

        for sy in (-0.32, 0.32):
            cable_data = bpy.data.curves.new(f"TopHarness_{sy}", type="CURVE")
            cable_data.dimensions = "3D"
            cable_data.bevel_depth = 0.012
            cable_data.bevel_resolution = 3
            spline = cable_data.splines.new("BEZIER")
            spline.bezier_points.add(3)
            for bp, co in zip(spline.bezier_points, [(-0.46, sy, 0.76), (-0.16, sy, 0.82), (0.18, sy, 0.82), (0.48, sy, 0.75)]):
                bp.co = co
                bp.handle_left_type = "AUTO"
                bp.handle_right_type = "AUTO"
            cable = bpy.data.objects.new(f"TopHarness_{sy}", cable_data)
            bpy.context.collection.objects.link(cable)
            cable.parent = root
            cable.data.materials.append(mat_dark)

        for sy in (-0.625, 0.625):
            for sx in (-0.31, 0.31):
                for sz in (-0.32, 0.40):
                    bpy.ops.mesh.primitive_cylinder_add(
                        vertices=12, radius=0.024, depth=0.022,
                        location=(sx, sy, sz), rotation=(math.pi * 0.5, 0, 0)
                    )
                    add_p(bpy.context.active_object, mat_alu, split_deg=25)

    # 2. Nadir L-band High-Gain Helical Phased Array (-Z facing Earth)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.80))
    ant_deck = bpy.context.active_object
    ant_deck.scale = (1.08, 1.04, 0.08)
    add_p(ant_deck, mat_dark, split_deg=25, bevel_w=0.01)

    if detailed:
        el_idx = 0
        for gx in (-0.34, -0.11, 0.11, 0.34):
            for gy in (-0.34, -0.11, 0.11, 0.34):
                if abs(gx) > 0.30 and abs(gy) > 0.30:
                    continue
                el_idx += 1
                # Metallic ground-plane cup reflector
                bpy.ops.mesh.primitive_cone_add(
                    vertices=18, radius1=0.072, radius2=0.052, depth=0.065,
                    location=(gx, gy, -0.865)
                )
                add_p(bpy.context.active_object, mat_alu, split_deg=32)
                # Dielectric central mast
                bpy.ops.mesh.primitive_cylinder_add(
                    vertices=12, radius=0.016, depth=0.22,
                    location=(gx, gy, -0.95)
                )
                add_p(bpy.context.active_object, mat_dark, split_deg=30)
                # Spiral gold helical L-band radiator coil
                add_helical_coil(
                    f"{name}_Helix_{el_idx}",
                    root,
                    (gx, gy),
                    z_top=-0.86,
                    z_bot=-1.07,
                    radius=0.044,
                    turns=3.5,
                    wire_radius=0.0085,
                    mat=mat_copper,
                )
                # Cyan L-band phase tip
                bpy.ops.mesh.primitive_uv_sphere_add(
                    segments=10, ring_count=8, radius=0.024,
                    location=(gx, gy, -1.075)
                )
                add_p(bpy.context.active_object, mat_cyan, split_deg=None)

        # Corner Laser Retroreflector Array (LRA)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.085, depth=0.045,
            location=(0.36, -0.36, -0.86)
        )
        add_p(bpy.context.active_object, mat_alu, split_deg=30)

    # 3. Dual 3-Panel Aluminum-Framed Silicon Solar Wings
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=18, radius=0.11, depth=0.26,
            location=(side * 0.72, 0, 0), rotation=(0, math.pi * 0.5, 0)
        )
        add_p(bpy.context.active_object, mat_dark, split_deg=30)
        for dy in (-0.18, 0.18):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=12, radius=0.030, depth=0.96,
                location=(side * 1.15, dy * 0.6, 0), rotation=(0, math.pi * 0.5, side * -dy * 0.55)
            )
            add_p(bpy.context.active_object, mat_alu, split_deg=35)

        num_p = 3 if detailed else 2
        for p in range(num_p):
            px = side * (2.22 + p * 1.48)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, 0, 0), rotation=(0.24, 0, 0))
            frame = bpy.context.active_object
            frame.scale = (1.38, 1.18, 0.046)
            add_p(frame, mat_alu, split_deg=22, bevel_w=0.008)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, 0, 0), rotation=(0.24, 0, 0))
            cell = bpy.context.active_object
            cell.scale = (1.30, 1.09, 0.058)
            add_p(cell, mat_solar, split_deg=22)

            panel_angle = 0.24
            ca, sa = math.cos(panel_angle), math.sin(panel_angle)
            for gx in (-0.43, -0.215, 0.0, 0.215, 0.43):
                dz = 0.032
                bpy.ops.mesh.primitive_cube_add(
                    size=1.0, location=(px + gx, -dz * sa, dz * ca), rotation=(panel_angle, 0, 0)
                )
                busbar = bpy.context.active_object
                busbar.scale = (0.009, 1.035, 0.006)
                add_p(busbar, mat_busbar, split_deg=20)
            for gy in (-0.36, 0.0, 0.36):
                dz = 0.033
                bpy.ops.mesh.primitive_cube_add(
                    size=1.0, location=(px, gy * ca - dz * sa, gy * sa + dz * ca), rotation=(panel_angle, 0, 0)
                )
                busbar = bpy.context.active_object
                busbar.scale = (1.24, 0.008, 0.006)
                add_p(busbar, mat_busbar, split_deg=20)

            if p < num_p - 1:
                hx = side * (2.22 + p * 1.48 + 0.74)
                for hy in (-0.38, 0.38):
                    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx, hy, 0), rotation=(0.24, 0, 0))
                    hg = bpy.context.active_object
                    hg.scale = (0.14, 0.07, 0.06)
                    add_p(hg, mat_alu, split_deg=25, bevel_w=0.006)

    root.scale = (scale, scale, scale)
    return root


def setup_milkyway_space_world(scene, sun_dir_vec, brightness=1.28):
    """
    Deep cobalt Milky Way space sky (#0E1F45 -> #1B3566) with LightPath IsCameraRay
    so background stars remain crisp to the camera while indirect diffuse ambient
    on the satellite & Earth keeps deep cinematic space shadow contrast.
    """
    world = bpy.data.worlds.new("MilkyWaySpaceWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Strength"].default_value = brightness

    bg_ind = nt.nodes.new("ShaderNodeBackground")
    bg_ind.inputs["Color"].default_value = (0.032, 0.072, 0.18, 1.0)
    bg_ind.inputs["Strength"].default_value = 0.32

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bg_ind.outputs["Background"], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    z_map = nt.nodes.new("ShaderNodeMapRange")
    z_map.clamp = True
    z_map.inputs["From Min"].default_value = -0.5
    z_map.inputs["From Max"].default_value = 0.75
    nt.links.new(sep.outputs["Z"], z_map.inputs["Value"])

    base_ramp = nt.nodes.new("ShaderNodeValToRGB")
    base_ramp.color_ramp.elements[0].position = 0.0
    base_ramp.color_ramp.elements[0].color = (0.022, 0.058, 0.168, 1.0)
    base_ramp.color_ramp.elements[1].position = 1.0
    base_ramp.color_ramp.elements[1].color = (0.054, 0.128, 0.295, 1.0)
    nt.links.new(z_map.outputs["Result"], base_ramp.inputs["Fac"])

    mw_dot = nt.nodes.new("ShaderNodeVectorMath")
    mw_dot.operation = "DOT_PRODUCT"
    mw_dot.inputs[1].default_value = (0.44, -0.32, 0.84)
    nt.links.new(tc.outputs["Generated"], mw_dot.inputs[0])

    mw_abs = nt.nodes.new("ShaderNodeMath")
    mw_abs.operation = "ABSOLUTE"
    nt.links.new(mw_dot.outputs["Value"], mw_abs.inputs[0])

    mw_band = nt.nodes.new("ShaderNodeMapRange")
    mw_band.interpolation_type = "SMOOTHSTEP"
    mw_band.clamp = True
    mw_band.inputs["From Min"].default_value = 0.0
    mw_band.inputs["From Max"].default_value = 0.24
    mw_band.inputs["To Min"].default_value = 1.0
    mw_band.inputs["To Max"].default_value = 0.0
    nt.links.new(mw_abs.outputs["Value"], mw_band.inputs["Value"])

    mw_noise = nt.nodes.new("ShaderNodeTexNoise")
    mw_noise.inputs["Scale"].default_value = 14.0
    mw_noise.inputs["Detail"].default_value = 9.0
    mw_noise.inputs["Roughness"].default_value = 0.65
    mw_noise.inputs["Distortion"].default_value = 0.85
    nt.links.new(tc.outputs["Generated"], mw_noise.inputs["Vector"])

    mw_col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    mw_col_ramp.color_ramp.elements[0].position = 0.30
    mw_col_ramp.color_ramp.elements[0].color = (0.04, 0.11, 0.28, 1.0)
    c1 = mw_col_ramp.color_ramp.elements.new(0.56)
    c1.color = (0.24, 0.40, 0.68, 1.0)
    mw_col_ramp.color_ramp.elements[-1].position = 0.80
    mw_col_ramp.color_ramp.elements[-1].color = (0.76, 0.58, 0.42, 1.0)
    nt.links.new(mw_noise.outputs["Fac"], mw_col_ramp.inputs["Fac"])

    mw_mix, f_mw, a_mw, b_mw, res_mw = make_mix_rgba(nt.nodes, "ADD")
    nt.links.new(mw_band.outputs["Result"], f_mw)
    nt.links.new(base_ramp.outputs["Color"], a_mw)
    nt.links.new(mw_col_ramp.outputs["Color"], b_mw)

    star1 = nt.nodes.new("ShaderNodeTexVoronoi")
    star1.inputs["Scale"].default_value = 540.0
    nt.links.new(tc.outputs["Generated"], star1.inputs["Vector"])
    s1_r = nt.nodes.new("ShaderNodeValToRGB")
    s1_r.color_ramp.elements[0].position = 0.0
    s1_r.color_ramp.elements[0].color = (2.6, 2.4, 2.0, 1.0)
    s1_r.color_ramp.elements[1].position = 0.085
    s1_r.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(star1.outputs["Distance"], s1_r.inputs["Fac"])

    star2 = nt.nodes.new("ShaderNodeTexVoronoi")
    star2.inputs["Scale"].default_value = 980.0
    nt.links.new(tc.outputs["Generated"], star2.inputs["Vector"])
    s2_r = nt.nodes.new("ShaderNodeValToRGB")
    s2_r.color_ramp.elements[0].position = 0.0
    s2_r.color_ramp.elements[0].color = (1.6, 1.9, 2.5, 1.0)
    s2_r.color_ramp.elements[1].position = 0.075
    s2_r.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(star2.outputs["Distance"], s2_r.inputs["Fac"])

    add_st1, f_s1, a_s1, b_s1, res_s1 = make_mix_rgba(nt.nodes, "ADD")
    f_s1.default_value = 1.0
    nt.links.new(res_mw, a_s1)
    nt.links.new(s1_r.outputs["Color"], b_s1)

    add_st, f_s2, a_s2, b_s2, res_s2 = make_mix_rgba(nt.nodes, "ADD")
    f_s2.default_value = 0.90
    nt.links.new(res_s1, a_s2)
    nt.links.new(s2_r.outputs["Color"], b_s2)

    nt.links.new(res_s2, bg_cam.inputs["Color"])


def render_act02_orbit(args):
    """Act 2 (22-44s, 660 frames): Cycles 8K Earth + Volumetric Rayleigh Atmosphere + Helical BDS-3."""
    print("=== Building Act 02 Cycles: 8K Earth, Volumetric Rayleigh Atmosphere & BDS-3 ===")
    clear_scene()
    scene = bpy.context.scene
    configure_cinema_cycles(
        scene,
        samples=args.samples,
        res_scale=args.res_scale,
        exposure=-0.72,
        glare_thresh=1.02,
        glare_mix=-0.82,
        vignette_amt=0.11,
        quality=args.quality,
        volume_bounces=0,
    )

    total_frames = 660
    scene.frame_start = 1
    scene.frame_end = total_frames

    sun_dir = Vector((-0.88, 0.36, 0.30)).normalized()
    setup_milkyway_space_world(scene, sun_dir, brightness=1.28)

    bpy.ops.object.light_add(type="SUN", location=(-30, 16, 16))
    sun_light = bpy.context.active_object
    sun_light.data.energy = 5.4
    sun_light.data.color = (1.0, 0.94, 0.84)
    sun_light.data.angle = math.radians(0.55)
    sun_light.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()

    sat = build_beidou_satellite_boxbus("BDS3_Act02", scale=0.60, detailed=True)
    sat_keys = [
        (1,   (-2.6, -1.4,  3.1), (math.radians(12), math.radians(-14), math.radians(22))),
        (220, (-0.8, -0.5,  3.6), (math.radians(10), math.radians(-5),  math.radians(8))),
        (440, ( 1.2,  0.6,  3.9), (math.radians(14), math.radians(8),   math.radians(-8))),
        (660, ( 3.2,  1.8,  4.2), (math.radians(16), math.radians(14),  math.radians(-18))),
    ]
    for f, loc, rot in sat_keys:
        sat.location = loc
        sat.rotation_euler = rot
        sat.keyframe_insert("location", frame=f)
        sat.keyframe_insert("rotation_euler", frame=f)
    set_all_keyframes_bezier(sat)

    def add_tracked_area(name, loc, energy, size, color):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.active_object
        lt.name = name
        lt.data.energy = energy
        lt.data.shape = "DISK"
        lt.data.size = size
        lt.data.color = color
        if os.environ.get("ACT2_FAST_AREA", "0") == "1" and hasattr(lt, "visible_volume_scatter"):
            lt.visible_volume_scatter = False
        tr = lt.constraints.new(type="TRACK_TO")
        tr.target = sat
        tr.track_axis = "TRACK_NEGATIVE_Z"
        tr.up_axis = "UP_Y"
        return lt

    # Earthshine blue bounce aimed directly at nadir helical array & lower gold MLI
    add_tracked_area("OrbitEarthshineBounce", (0.0, -14.0, -10.0), 5400.0, 18.0, (0.44, 0.78, 1.0))
    # Camera-side warm solar reflector so crinkled gold MLI, bevelled rails & solar wafers gleam in all frames
    add_tracked_area("OrbitSatFrontFill", (2.0, -24.0, 9.0), 5600.0, 16.0, (1.0, 0.90, 0.72))
    # Upper-left rim/top bounce for solar wing busbars & Ka-band dish
    add_tracked_area("OrbitSoftSolarBounce", (-10.0, -14.0, 12.0), 4600.0, 14.0, (1.0, 0.92, 0.80))

    earth_root, earth_surf, earth_clouds, _, _ = build_earth_system(
        sun_dir_vec=sun_dir,
        radius=28.0,
        center=(2.0, 18.0, -25.8),
        name_prefix="Act02_Earth",
    )
    earth_surf.rotation_euler = (math.radians(-28), math.radians(12), math.radians(-58))
    earth_clouds.rotation_euler = (math.radians(-28), math.radians(12), math.radians(-54))

    earth_surf.keyframe_insert("rotation_euler", frame=1)
    earth_clouds.keyframe_insert("rotation_euler", frame=1)
    earth_surf.rotation_euler.z += math.radians(16)
    earth_clouds.rotation_euler.z += math.radians(22)
    earth_surf.keyframe_insert("rotation_euler", frame=total_frames)
    earth_clouds.keyframe_insert("rotation_euler", frame=total_frames)
    set_all_keyframes_bezier(earth_surf)
    set_all_keyframes_bezier(earth_clouds)

    # Whisper-thin translucent gold orbital trajectory filament behind Earth
    mat_orb = bpy.data.materials.new("OrbitGoldTranslucent")
    mat_orb.use_nodes = True
    nto = mat_orb.node_tree
    nto.nodes.clear()
    out_o = nto.nodes.new("ShaderNodeOutputMaterial")
    mix_o = nto.nodes.new("ShaderNodeMixShader")
    mix_o.inputs["Fac"].default_value = 0.36
    tr_o = nto.nodes.new("ShaderNodeBsdfTransparent")
    em_o = nto.nodes.new("ShaderNodeEmission")
    em_o.inputs["Color"].default_value = (1.0, 0.80, 0.40, 1.0)
    em_o.inputs["Strength"].default_value = 0.95
    nto.links.new(tr_o.outputs["BSDF"], mix_o.inputs[1])
    nto.links.new(em_o.outputs["Emission"], mix_o.inputs[2])
    nto.links.new(mix_o.outputs["Shader"], out_o.inputs["Surface"])

    bpy.ops.curve.primitive_bezier_circle_add(radius=32.0, location=(2.0, 18.0, -25.8))
    orb_ring = bpy.context.active_object
    orb_ring.rotation_euler = (math.radians(52), math.radians(-24), 0)
    orb_ring.data.resolution_u = 128
    orb_ring.data.bevel_depth = 0.013
    orb_ring.visible_shadow = False
    orb_ring.data.materials.append(mat_orb)

    cam_target = bpy.data.objects.new("CamTarget_Act02", None)
    bpy.context.collection.objects.link(cam_target)

    bpy.ops.object.camera_add(location=(-8.5, -24.0, 7.6))
    cam = bpy.context.active_object
    scene.camera = cam
    cam.data.lens = 95.0
    cam.data.clip_start = 0.2
    cam.data.clip_end = 600.0
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = sat
    cam.data.dof.aperture_fstop = 8.0

    track = cam.constraints.new(type="TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam_keys = [
        (1,   (-9.5, -24.0,  7.8), (-1.4, 2.0, 1.8), 100.0),
        (290, (-2.0, -25.5,  8.6), ( 0.0, 2.6, 2.2),  92.0),
        (560, ( 5.0, -28.0, 10.0), ( 1.8, 3.6, 2.5),  85.0),
        (660, ( 7.2, -29.5, 10.6), ( 2.5, 4.2, 2.6),  84.0),
    ]
    for f, cloc, tloc, lens in cam_keys:
        cam.location = cloc
        cam.keyframe_insert("location", frame=f)
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
        cam_target.location = tloc
        cam_target.keyframe_insert("location", frame=f)
    set_all_keyframes_bezier(cam)
    set_all_keyframes_bezier(cam_target)

    out_dir = resolve_act_out_dir(args, "act02_orbit")
    os.makedirs(out_dir, exist_ok=True)
    render_sequence(scene, out_dir, args, preview_frames=[76, 196, 360, 560])


def build_craggy_coastal_mountains(parent_root):
    """Multi-frequency ridged coastal mountains with Poly Haven rock PBR & aerial perspective."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=180, y_subdivisions=76, size=1.0, location=(10, 175, -1.0))
    mtn = bpy.context.active_object
    mtn.scale = (460.0, 145.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)

    for v in mtn.data.vertices:
        x = v.co.x
        y = v.co.y - 175.0
        env_y = max(0.0, 1.0 - (y / 72.0) ** 2)
        env_x = max(0.0, 1.0 - (x / 235.0) ** 4)
        r1 = (1.0 - abs(math.sin(x * 0.017 + y * 0.008 + 0.6))) ** 1.35 * 34.0
        r2 = (1.0 - abs(math.cos(x * 0.043 - y * 0.031))) ** 1.6 * 15.0
        r3 = abs(math.sin(x * 0.11 + y * 0.09) * math.cos(x * 0.08 - y * 0.13)) * 6.5
        r4 = math.sin(x * 0.27 + y * 0.22) * 1.9
        valley_dip = 1.0 - 0.36 * math.exp(-((x - 45.0) / 68.0) ** 2)
        h = (r1 + r2 + r3 + r4) * env_y * env_x * valley_dip
        v.co.z = max(-1.0, h - 2.0)
    mtn.data.update()
    mtn.parent = parent_root
    smooth_shade(mtn)

    mat = bpy.data.materials.new("CraggyMountainAerial")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Metallic", 0.0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (16.0, 7.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    rock_diff = find_optional_asset("pbr_rock_face_03_diff_2k.jpg")
    rock_nor = find_optional_asset("pbr_rock_face_03_nor_2k.jpg")
    rock_rough = find_optional_asset("pbr_rock_face_03_rough_2k.jpg")

    if rock_diff:
        idiff = nt.nodes.new("ShaderNodeTexImage")
        idiff.image = bpy.data.images.load(rock_diff, check_existing=True)
        nt.links.new(mp.outputs["Vector"], idiff.inputs["Vector"])
        mix_air, f_ma, a_ma, b_ma, res_ma = make_mix_rgba(nt.nodes, "MIX")
        f_ma.default_value = 0.52
        b_ma.default_value = (0.30, 0.38, 0.56, 1.0)
        nt.links.new(idiff.outputs["Color"], a_ma)
        nt.links.new(res_ma, bsdf.inputs["Base Color"])
    else:
        set_bsdf_input(bsdf, "Base Color", (0.28, 0.34, 0.48, 1.0))

    if rock_rough:
        irgh = nt.nodes.new("ShaderNodeTexImage")
        irgh.image = bpy.data.images.load(rock_rough, check_existing=True)
        try:
            irgh.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(mp.outputs["Vector"], irgh.inputs["Vector"])
        nt.links.new(irgh.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        set_bsdf_input(bsdf, "Roughness", 0.90)

    if rock_nor:
        inor = nt.nodes.new("ShaderNodeTexImage")
        inor.image = bpy.data.images.load(rock_nor, check_existing=True)
        try:
            inor.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(mp.outputs["Vector"], inor.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.2
        nt.links.new(inor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    set_bsdf_input(bsdf, ["Emission Color", "Emission"], (0.28, 0.36, 0.54, 1.0))
    set_bsdf_input(bsdf, "Emission Strength", 0.14)
    mtn.data.materials.append(mat)
    return mtn


def build_wet_asphalt_material():
    """Wet golden-hour asphalt using pbr_asphalt_02_* with raytraced puddle clearcoat reflections."""
    mat = bpy.data.materials.new("WetGoldenAsphalt_Cycles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Metallic", 0.04)
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], 0.78)
    set_bsdf_input(bsdf, "Coat Weight", 0.82)
    set_bsdf_input(bsdf, "Coat Roughness", 0.045)
    set_bsdf_input(bsdf, "Coat IOR", 1.333)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    diff_p = find_optional_asset("pbr_asphalt_02_diff_2k.jpg", "asphalt_diff.jpg")
    nor_p = find_optional_asset("pbr_asphalt_02_nor_2k.jpg", "asphalt_nor.jpg")
    rough_p = find_optional_asset("pbr_asphalt_02_rough_2k.jpg", "asphalt_rough.jpg")

    # Deck mesh has scale applied (320m x 14.4m), so Object coords map 1:1 in meters!
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.24, 0.24, 0.24)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    puddle_n = nt.nodes.new("ShaderNodeTexNoise")
    puddle_n.inputs["Scale"].default_value = 0.09
    puddle_n.inputs["Detail"].default_value = 6.0
    puddle_n.inputs["Roughness"].default_value = 0.56
    nt.links.new(tc.outputs["Object"], puddle_n.inputs["Vector"])

    puddle_mask = nt.nodes.new("ShaderNodeMapRange")
    puddle_mask.interpolation_type = "SMOOTHSTEP"
    puddle_mask.clamp = True
    puddle_mask.inputs["From Min"].default_value = 0.44
    puddle_mask.inputs["From Max"].default_value = 0.62
    nt.links.new(puddle_n.outputs["Fac"], puddle_mask.inputs["Value"])

    if diff_p:
        img_d = nt.nodes.new("ShaderNodeTexImage")
        img_d.image = bpy.data.images.load(diff_p, check_existing=True)
        nt.links.new(mapping.outputs["Vector"], img_d.inputs["Vector"])
        hsv_a = nt.nodes.new("ShaderNodeHueSaturation")
        hsv_a.inputs["Value"].default_value = 0.30
        nt.links.new(img_d.outputs["Color"], hsv_a.inputs["Color"])
        # Wet puddles look darker than damp asphalt
        dark_puddle, f_dp, a_dp, b_dp, res_dp = make_mix_rgba(nt.nodes, "MIX")
        b_dp.default_value = (0.025, 0.032, 0.048, 1.0)
        nt.links.new(puddle_mask.outputs["Result"], f_dp)
        nt.links.new(hsv_a.outputs["Color"], a_dp)
        nt.links.new(res_dp, bsdf.inputs["Base Color"])
    else:
        set_bsdf_input(bsdf, "Base Color", (0.08, 0.10, 0.14, 1.0))

    # Roughness: puddles -> 0.032 mirror-like, damp aggregate -> 0.28..0.52
    r_puddle = nt.nodes.new("ShaderNodeMapRange")
    r_puddle.clamp = True
    r_puddle.inputs["To Min"].default_value = 0.44
    r_puddle.inputs["To Max"].default_value = 0.032
    nt.links.new(puddle_mask.outputs["Result"], r_puddle.inputs["Value"])

    if rough_p:
        img_r = nt.nodes.new("ShaderNodeTexImage")
        img_r.image = bpy.data.images.load(rough_p, check_existing=True)
        try:
            img_r.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(mapping.outputs["Vector"], img_r.inputs["Vector"])
        r_bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(img_r.outputs["Color"], r_bw.inputs["Color"])

        r_mix, f_rm, a_rm, b_rm, res_rm = make_mix_float(nt.nodes)
        b_rm.default_value = 0.032
        nt.links.new(puddle_mask.outputs["Result"], f_rm)
        nt.links.new(r_bw.outputs["Val"], a_rm)
        nt.links.new(res_rm, bsdf.inputs["Roughness"])
    else:
        nt.links.new(r_puddle.outputs["Result"], bsdf.inputs["Roughness"])

    if nor_p:
        img_n = nt.nodes.new("ShaderNodeTexImage")
        img_n.image = bpy.data.images.load(nor_p, check_existing=True)
        try:
            img_n.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(mapping.outputs["Vector"], img_n.inputs["Vector"])

        # Flatten micro-normal inside water puddles so sunset reflections stay glassy smooth
        n_strength = nt.nodes.new("ShaderNodeMapRange")
        n_strength.clamp = True
        n_strength.inputs["To Min"].default_value = 0.65
        n_strength.inputs["To Max"].default_value = 0.06
        nt.links.new(puddle_mask.outputs["Result"], n_strength.inputs["Value"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n_strength.outputs["Result"], nmap.inputs["Strength"])
        nt.links.new(img_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_brushed_concrete_material():
    """Architectural concrete PBR for tower legs, crossbeams, and deck parapet."""
    mat = bpy.data.materials.new("BridgeArchConcrete_Cycles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Metallic", 0.08)
    set_bsdf_input(bsdf, "Coat Weight", 0.10)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    col_r = nt.nodes.new("ShaderNodeValToRGB")
    col_r.color_ramp.elements[0].position = 0.25
    col_r.color_ramp.elements[0].color = (0.16, 0.20, 0.28, 1.0)
    col_r.color_ramp.elements[1].position = 0.78
    col_r.color_ramp.elements[1].color = (0.28, 0.33, 0.42, 1.0)
    nt.links.new(noise.outputs["Fac"], col_r.inputs["Fac"])
    nt.links.new(col_r.outputs["Color"], bsdf.inputs["Base Color"])

    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["To Min"].default_value = 0.40
    r_map.inputs["To Max"].default_value = 0.64
    nt.links.new(noise.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.03
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_sunset_cloud_volume_material():
    """
    True Cycles 3D Principled Volume sunset cloud bank shader:
    - Smoothly fades to 0 on all 6 faces of the domain box (zero box borders)
    - Carves a soft central canyon corridor along the dive trajectory
    - Forward-scattering Anisotropy=0.64 produces golden rim-lit sunset glow
    """
    mat = bpy.data.materials.new("Act05_SunsetCloudBankVol")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Anisotropy"].default_value = 0.64
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep_g = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep_g.inputs["Vector"])

    # Warm cream-gold sunlit tops -> dusky rose-coral bases
    col_grad = nt.nodes.new("ShaderNodeValToRGB")
    col_grad.color_ramp.elements[0].position = 0.15
    col_grad.color_ramp.elements[0].color = (0.72, 0.44, 0.46, 1.0)
    m1 = col_grad.color_ramp.elements.new(0.50)
    m1.color = (0.95, 0.68, 0.48, 1.0)
    col_grad.color_ramp.elements[-1].position = 0.85
    col_grad.color_ramp.elements[-1].color = (1.0, 0.90, 0.74, 1.0)
    nt.links.new(sep_g.outputs["Z"], col_grad.inputs["Fac"])
    nt.links.new(col_grad.outputs["Color"], vol.inputs["Color"])

    # Smooth 3D box envelope [0..1] -> 0 at all edges
    def axis_bell(inp, lo_a, lo_b, hi_a, hi_b):
        up = nt.nodes.new("ShaderNodeMapRange")
        up.interpolation_type = "SMOOTHSTEP"
        up.clamp = True
        up.inputs["From Min"].default_value = lo_a
        up.inputs["From Max"].default_value = lo_b
        nt.links.new(inp, up.inputs["Value"])

        dn = nt.nodes.new("ShaderNodeMapRange")
        dn.interpolation_type = "SMOOTHSTEP"
        dn.clamp = True
        dn.inputs["From Min"].default_value = hi_a
        dn.inputs["From Max"].default_value = hi_b
        dn.inputs["To Min"].default_value = 1.0
        dn.inputs["To Max"].default_value = 0.0
        nt.links.new(inp, dn.inputs["Value"])

        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(up.outputs["Result"], mul.inputs[0])
        nt.links.new(dn.outputs["Result"], mul.inputs[1])
        return mul.outputs["Value"]

    env_x = axis_bell(sep_g.outputs["X"], 0.0, 0.18, 0.82, 1.0)
    env_y = axis_bell(sep_g.outputs["Y"], 0.0, 0.18, 0.82, 1.0)
    env_z = axis_bell(sep_g.outputs["Z"], 0.0, 0.25, 0.70, 1.0)

    exy = nt.nodes.new("ShaderNodeMath"); exy.operation = "MULTIPLY"
    nt.links.new(env_x, exy.inputs[0]); nt.links.new(env_y, exy.inputs[1])
    env_xyz = nt.nodes.new("ShaderNodeMath"); env_xyz.operation = "MULTIPLY"
    nt.links.new(exy.outputs["Value"], env_xyz.inputs[0]); nt.links.new(env_z, env_xyz.inputs[1])

    # Clear central dive canyon around (X=0.48, Y=0.35) in Generated space
    dx = nt.nodes.new("ShaderNodeMath"); dx.operation = "SUBTRACT"
    dx.inputs[1].default_value = 0.48
    nt.links.new(sep_g.outputs["X"], dx.inputs[0])
    dy = nt.nodes.new("ShaderNodeMath"); dy.operation = "SUBTRACT"
    dy.inputs[1].default_value = 0.35
    nt.links.new(sep_g.outputs["Y"], dy.inputs[0])

    dx2 = nt.nodes.new("ShaderNodeMath"); dx2.operation = "MULTIPLY"
    nt.links.new(dx.outputs["Value"], dx2.inputs[0]); nt.links.new(dx.outputs["Value"], dx2.inputs[1])
    dy2 = nt.nodes.new("ShaderNodeMath"); dy2.operation = "MULTIPLY"
    nt.links.new(dy.outputs["Value"], dy2.inputs[0]); nt.links.new(dy.outputs["Value"], dy2.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath"); r2.operation = "ADD"
    nt.links.new(dx2.outputs["Value"], r2.inputs[0]); nt.links.new(dy2.outputs["Value"], r2.inputs[1])

    corridor_clear = nt.nodes.new("ShaderNodeMapRange")
    corridor_clear.interpolation_type = "SMOOTHSTEP"
    corridor_clear.clamp = True
    corridor_clear.inputs["From Min"].default_value = 0.008
    corridor_clear.inputs["From Max"].default_value = 0.055
    corridor_clear.inputs["To Min"].default_value = 0.05
    corridor_clear.inputs["To Max"].default_value = 1.0
    nt.links.new(r2.outputs["Value"], corridor_clear.inputs["Value"])

    # Billowy multi-octave 3D cumulus noise in world coordinates
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    mp_n = nt.nodes.new("ShaderNodeMapping")
    mp_n.inputs["Scale"].default_value = (0.045, 0.045, 0.085)
    nt.links.new(geom.outputs["Position"], mp_n.inputs["Vector"])

    c_noise = nt.nodes.new("ShaderNodeTexNoise")
    c_noise.inputs["Scale"].default_value = 1.65
    c_noise.inputs["Detail"].default_value = 7.0
    c_noise.inputs["Roughness"].default_value = 0.62
    c_noise.inputs["Distortion"].default_value = 0.48
    nt.links.new(mp_n.outputs["Vector"], c_noise.inputs["Vector"])

    n_map = nt.nodes.new("ShaderNodeMapRange")
    n_map.interpolation_type = "SMOOTHSTEP"
    n_map.clamp = True
    n_map.inputs["From Min"].default_value = 0.44
    n_map.inputs["From Max"].default_value = 0.74
    n_map.inputs["To Min"].default_value = 0.0
    n_map.inputs["To Max"].default_value = 0.16
    nt.links.new(c_noise.outputs["Fac"], n_map.inputs["Value"])

    d1 = nt.nodes.new("ShaderNodeMath"); d1.operation = "MULTIPLY"
    nt.links.new(n_map.outputs["Result"], d1.inputs[0])
    nt.links.new(env_xyz.outputs["Value"], d1.inputs[1])

    d2 = nt.nodes.new("ShaderNodeMath"); d2.operation = "MULTIPLY"
    nt.links.new(d1.outputs["Value"], d2.inputs[0])
    nt.links.new(corridor_clear.outputs["Result"], d2.inputs[1])
    nt.links.new(d2.outputs["Value"], vol.inputs["Density"])
    return mat


def make_metallic_car_paint():
    mat = bpy.data.materials.new("CoupeMetallicSilverBlue_Cycles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Base Color", (0.56, 0.72, 0.90, 1.0))
    set_bsdf_input(bsdf, "Metallic", 0.92)
    set_bsdf_input(bsdf, "Roughness", 0.10)
    set_bsdf_input(bsdf, "Coat Weight", 1.0)
    set_bsdf_input(bsdf, "Coat Roughness", 0.025)
    set_bsdf_input(bsdf, "Coat IOR", 1.55)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Subtle metallic flake micro-shimmer
    tc = nt.nodes.new("ShaderNodeTexCoord")
    flake = nt.nodes.new("ShaderNodeTexVoronoi")
    flake.inputs["Scale"].default_value = 420.0
    nt.links.new(tc.outputs["Object"], flake.inputs["Vector"])
    r_fl = nt.nodes.new("ShaderNodeMapRange")
    r_fl.clamp = True
    r_fl.inputs["To Min"].default_value = 0.075
    r_fl.inputs["To Max"].default_value = 0.145
    nt.links.new(flake.outputs["Distance"], r_fl.inputs["Value"])
    nt.links.new(r_fl.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def make_tinted_auto_glass():
    mat = bpy.data.materials.new("CoupeDarkTintedGlass_Cycles")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Base Color", (0.04, 0.08, 0.14, 1.0))
    set_bsdf_input(bsdf, "Metallic", 0.15)
    set_bsdf_input(bsdf, "Roughness", 0.025)
    set_bsdf_input(bsdf, "IOR", 1.52)
    set_bsdf_input(bsdf, "Transmission Weight", 0.42)
    set_bsdf_input(bsdf, "Coat Weight", 1.0)
    set_bsdf_input(bsdf, "Coat Roughness", 0.02)
    return mat


def build_aerodynamic_coupe(parent_root):
    """
    Automotive commercial-grade subdivided wide-body GT coupe with:
    - Metallic clearcoat paint with metallic flake roughness
    - Dark tinted refractive glass + sculpted interior silhouette
    - Sculpted side mirrors, rear carbon diffuser & trunk lip spoiler
    - Rotating 5-spoke wheels (WheelHub pivots) + stationary gold brake calipers
    - Glowing LED DRLs + full-width crimson taillights + forward headlight SPOT beams
    """
    car = bpy.data.objects.new("SmartCoupe", None)
    bpy.context.collection.objects.link(car)
    car.parent = parent_root
    car.location = (-48.0, -2.1, 8.84)

    mat_paint = make_metallic_car_paint()
    mat_glass = make_tinted_auto_glass()
    mat_interior = make_pbr_metal("CoupeInterior", (0.03, 0.035, 0.045, 1.0), rough=0.82, metal=0.05, coat=0.0)
    mat_carbon = make_pbr_metal("CoupeCarbonTrim", (0.07, 0.09, 0.13, 1.0), rough=0.32, metal=0.35, coat=0.35)
    mat_tire = make_pbr_metal("CoupeTireRubber", (0.04, 0.045, 0.055, 1.0), rough=0.76, metal=0.0, coat=0.0)
    mat_rim = make_pbr_metal("CoupeAlloySpoke", (0.88, 0.91, 0.95, 1.0), rough=0.12, metal=0.97, coat=0.55)
    mat_caliper = make_pbr_metal("CoupeGoldCaliper", (0.95, 0.62, 0.14, 1.0), rough=0.22, metal=0.88, coat=0.40)
    mat_head = make_emissive_material("CoupeHeadDRL", (0.92, 0.98, 1.0), strength=15.0)
    mat_tail = make_emissive_material("CoupeTailBar", (1.0, 0.16, 0.18), strength=16.0)
    mat_gnss = make_emissive_material("CoupeGNSSCore", (0.28, 0.88, 1.0), strength=8.5)

    def link_m(obj, mat, split_deg=None, parent_obj=car):
        obj.parent = parent_obj
        obj.data.materials.append(mat)
        smooth_shade(obj, split_deg=split_deg)
        return obj

    # 1. Subsurf Wide-body GT Body
    mesh_b = bpy.data.meshes.new("CoupeBodyMesh")
    bm = bmesh.new()
    sections = [
        (-2.62, 1.18, 1.02, 0.34, 0.88),
        (-2.10, 1.44, 1.28, 0.20, 1.02),
        (-1.28, 1.50, 1.32, 0.20, 1.04),
        (-0.12, 1.38, 1.24, 0.20, 0.98),
        ( 1.28, 1.48, 1.30, 0.20, 0.94),
        ( 2.08, 1.32, 1.14, 0.22, 0.78),
        ( 2.66, 0.98, 0.84, 0.26, 0.58),
    ]
    rings = []
    for x, wb, wt, zb, zt in sections:
        v0 = bm.verts.new((x, -wb, zb))
        v1 = bm.verts.new((x,  wb, zb))
        v2 = bm.verts.new((x,  wt, zt))
        v3 = bm.verts.new((x, -wt, zt))
        rings.append((v0, v1, v2, v3))
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((a[k], a[kn], b[kn], b[k]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_b)
    bm.free()

    body_obj = bpy.data.objects.new("CoupeBody", mesh_b)
    bpy.context.collection.objects.link(body_obj)
    sub_b = body_obj.modifiers.new("Subsurf", "SUBSURF")
    sub_b.levels = 3
    sub_b.render_levels = 3
    link_m(body_obj, mat_paint)

    # 2. Dark Tinted Glass Cabin + Interior Seats/Dash Silhouette
    mesh_g = bpy.data.meshes.new("CoupeGreenhouseMesh")
    bmg = bmesh.new()
    g_sections = [
        (-1.82, 0.72, 0.50, 0.86, 0.96),
        (-1.05, 0.84, 0.62, 0.88, 1.32),
        (-0.15, 0.86, 0.66, 0.86, 1.36),
        ( 0.62, 0.82, 0.62, 0.84, 1.20),
        ( 1.32, 0.72, 0.56, 0.78, 0.86),
    ]
    grings = []
    for x, wb, wt, zb, zt in g_sections:
        grings.append((
            bmg.verts.new((x, -wb, zb)),
            bmg.verts.new((x,  wb, zb)),
            bmg.verts.new((x,  wt, zt)),
            bmg.verts.new((x, -wt, zt)),
        ))
    for i in range(len(grings) - 1):
        a, b = grings[i], grings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bmg.faces.new((a[k], a[kn], b[kn], b[k]))
    bmg.faces.new((grings[0][3], grings[0][2], grings[0][1], grings[0][0]))
    bmg.faces.new((grings[-1][0], grings[-1][1], grings[-1][2], grings[-1][3]))
    bmesh.ops.recalc_face_normals(bmg, faces=bmg.faces)
    bmg.to_mesh(mesh_g)
    bmg.free()

    glass_obj = bpy.data.objects.new("CoupeGlass", mesh_g)
    bpy.context.collection.objects.link(glass_obj)
    sub_g = glass_obj.modifiers.new("Subsurf", "SUBSURF")
    sub_g.levels = 3
    sub_g.render_levels = 3
    link_m(glass_obj, mat_glass)

    # Interior seats & dash
    for sy in (-0.28, 0.28):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.35, sy, 0.96), rotation=(0, -0.25, 0))
        seat = bpy.context.active_object
        seat.scale = (0.48, 0.36, 0.48)
        link_m(seat, mat_interior, split_deg=25)

    # Side mirrors, carbon diffuser & trunk lip spoiler
    for sy in (-0.98, 0.98):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.68, sy, 0.90), rotation=(0, 0, sy * -0.18))
        mir = bpy.context.active_object
        mir.scale = (0.18, 0.14, 0.08)
        link_m(mir, mat_carbon, split_deg=25)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.30, 0.0, 0.30))
    diffuser = bpy.context.active_object
    diffuser.scale = (0.28, 1.56, 0.16)
    link_m(diffuser, mat_carbon, split_deg=25)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.26, 0.0, 0.88), rotation=(0, -0.18, 0))
    spoiler = bpy.context.active_object
    spoiler.scale = (0.20, 1.48, 0.04)
    link_m(spoiler, mat_carbon, split_deg=25)

    # 3. Four Rotating 5-Spoke Wheels + Stationary Gold Brake Calipers
    wheel_hubs = []
    for w_idx, (wx, wy) in enumerate([(x, y) for x in (-1.38, 1.38) for y in (-0.80, 0.80)]):
        side_sign = 1.0 if wy > 0 else -1.0
        hub = bpy.data.objects.new(f"CoupeWheelHub_{w_idx}", None)
        bpy.context.collection.objects.link(hub)
        hub.parent = car
        hub.location = (wx, wy, 0.40)
        wheel_hubs.append(hub)

        # Tire (centered at hub local origin)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.29, minor_radius=0.115,
            major_segments=36, minor_segments=16,
            location=(0, 0, 0), rotation=(math.pi * 0.5, 0, 0)
        )
        tire = bpy.context.active_object
        tire.scale = (1.0, 1.0, 1.38)
        link_m(tire, mat_tire, parent_obj=hub)

        # Alloy outer rim ring
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.255, minor_radius=0.025,
            major_segments=32, minor_segments=12,
            location=(0, side_sign * 0.11, 0), rotation=(math.pi * 0.5, 0, 0)
        )
        link_m(bpy.context.active_object, mat_rim, parent_obj=hub)

        # Center hub cap
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=18, radius=0.065, depth=0.18,
            location=(0, side_sign * 0.05, 0), rotation=(math.pi * 0.5, 0, 0)
        )
        link_m(bpy.context.active_object, mat_rim, split_deg=30, parent_obj=hub)

        # 5 Forged spokes
        for sp in range(5):
            ang = (sp / 5.0) * math.pi * 2.0 + 0.3
            sx = math.cos(ang) * 0.135
            sz = math.sin(ang) * 0.135
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(sx, side_sign * 0.10, sz),
                rotation=(0, -ang, 0)
            )
            spoke = bpy.context.active_object
            spoke.scale = (0.23, 0.032, 0.042)
            link_m(spoke, mat_rim, split_deg=25, parent_obj=hub)

        # Stationary gold caliper attached to car chassis
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx - 0.12, wy + side_sign * 0.05, 0.42))
        cal = bpy.context.active_object
        cal.scale = (0.10, 0.06, 0.15)
        link_m(cal, mat_caliper, split_deg=25, parent_obj=car)

    # 4. Recessed LED Headlights + Headlight Spot Beams + Crimson Tailbar
    for sy in (-0.60, 0.60):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2.18, sy, 0.58), rotation=(0, 0.22, sy * -0.32))
        hl = bpy.context.active_object
        hl.scale = (0.34, 0.36, 0.06)
        link_m(hl, mat_head, split_deg=30)

        # Forward headlight spotlight casting warm-white beams on wet asphalt
        sp_d = bpy.data.lights.new(f"CoupeHeadSpot_{sy}", type="SPOT")
        sp_d.energy = 2600.0
        sp_d.color = (0.94, 0.97, 1.0)
        sp_d.spot_size = math.radians(42.0)
        sp_d.spot_blend = 0.58
        sp_d.shadow_soft_size = 0.15
        sp_o = bpy.data.objects.new(f"CoupeHeadSpotObj_{sy}", sp_d)
        sp_o.location = (2.35, sy, 0.58)
        sp_o.rotation_euler = Vector((1.0, 0.0, -0.10)).normalized().to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(sp_o)
        sp_o.parent = car

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.28, 0.0, 0.74))
    tl = bpy.context.active_object
    tl.scale = (0.10, 1.42, 0.07)
    link_m(tl, mat_tail, split_deg=30)

    # 5. Subtle taillight speed ribbons
    mat_trail = bpy.data.materials.new("CoupeTailLightTrail")
    mat_trail.use_nodes = True
    ntt = mat_trail.node_tree
    ntt.nodes.clear()
    out_t = ntt.nodes.new("ShaderNodeOutputMaterial")
    mix_t = ntt.nodes.new("ShaderNodeMixShader")
    tr_t = ntt.nodes.new("ShaderNodeBsdfTransparent")
    em_t = ntt.nodes.new("ShaderNodeEmission")
    em_t.inputs["Color"].default_value = (1.0, 0.22, 0.18, 1.0)
    em_t.inputs["Strength"].default_value = 4.8
    ntt.links.new(tr_t.outputs["BSDF"], mix_t.inputs[1])
    ntt.links.new(em_t.outputs["Emission"], mix_t.inputs[2])
    ntt.links.new(mix_t.outputs["Shader"], out_t.inputs["Surface"])

    tc_t = ntt.nodes.new("ShaderNodeTexCoord")
    sep_t = ntt.nodes.new("ShaderNodeSeparateXYZ")
    ntt.links.new(tc_t.outputs["UV"], sep_t.inputs["Vector"])
    fade_t = ntt.nodes.new("ShaderNodeMapRange")
    fade_t.clamp = True
    fade_t.inputs["To Min"].default_value = 0.0
    fade_t.inputs["To Max"].default_value = 0.48
    ntt.links.new(sep_t.outputs["X"], fade_t.inputs["Value"])
    ntt.links.new(fade_t.outputs["Result"], mix_t.inputs["Fac"])

    for ty in (-0.70, 0.70):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-6.2, ty, 0.72), rotation=(math.pi * 0.5, 0, 0))
        ribbon = bpy.context.active_object
        ribbon.scale = (7.4, 0.12, 1.0)
        ribbon.visible_shadow = False
        link_m(ribbon, mat_trail)

    # 6. Roof GNSS Antenna Pod + Cyan Ring
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.18, depth=0.08, location=(-0.30, 0.0, 1.38))
    link_m(bpy.context.active_object, mat_carbon, split_deg=30)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.16, minor_radius=0.028, location=(-0.30, 0.0, 1.43))
    link_m(bpy.context.active_object, mat_gnss)

    return car, wheel_hubs


def build_golden_hour_bridge_world(scene, z_base=-120.0):
    """
    Golden-Hour Cross-Sea Cable-Stayed Bridge:
    - Reflective wave-bumped ocean plane to horizon
    - Ridged coastal mountains + volumetric golden sunset cloud deck
    - Wet PBR asphalt bridge deck + architectural concrete diamond tower + symmetric fan steel cables
    - Subdivided Smart Coupe + 4 converging translucent satellite beams
    """
    root = bpy.data.objects.new("BridgeWorld_Root", None)
    bpy.context.collection.objects.link(root)
    root.location = (0.0, 0.0, z_base)

    # 1. Reflective Ocean Surface
    bpy.ops.mesh.primitive_plane_add(size=4800.0, location=(0, 200, 0))
    sea = bpy.context.active_object
    sea.parent = root
    mat_sea = bpy.data.materials.new("GoldenHourSea_Cycles")
    mat_sea.use_nodes = True
    nt = mat_sea.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf_input(bsdf, "Base Color", (0.04, 0.13, 0.28, 1.0))
    set_bsdf_input(bsdf, "Metallic", 0.15)
    set_bsdf_input(bsdf, "Roughness", 0.14)
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], 0.85)
    set_bsdf_input(bsdf, "Coat Weight", 0.35)
    set_bsdf_input(bsdf, "Coat Roughness", 0.08)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    wn1 = nt.nodes.new("ShaderNodeTexNoise")
    wn1.inputs["Scale"].default_value = 18.0
    wn1.inputs["Detail"].default_value = 5.0
    wn1.inputs["Roughness"].default_value = 0.48
    nt.links.new(tc.outputs["Object"], wn1.inputs["Vector"])

    wb = nt.nodes.new("ShaderNodeBump")
    wb.inputs["Strength"].default_value = 0.16
    wb.inputs["Distance"].default_value = 0.12
    nt.links.new(wn1.outputs["Fac"], wb.inputs["Height"])
    nt.links.new(wb.outputs["Normal"], bsdf.inputs["Normal"])
    sea.data.materials.append(mat_sea)

    # 2. Coastal Mountains
    build_craggy_coastal_mountains(root)

    # 3. Volumetric Sunset Cloud Banks in the dive corridor (z_world in [-56, -16]) & horizon clouds
    mat_cloud_vol = make_sunset_cloud_volume_material()
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 10.0, -36.0))
    dive_clouds = bpy.context.active_object
    dive_clouds.name = "Act05_DiveCloudBank"
    dive_clouds.scale = (210.0, 190.0, 42.0)
    dive_clouds.data.materials.append(mat_cloud_vol)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(10.0, 155.0, -76.0))
    horizon_clouds = bpy.context.active_object
    horizon_clouds.name = "Act05_HorizonCloudBank"
    horizon_clouds.scale = (360.0, 140.0, 28.0)
    horizon_clouds.data.materials.append(mat_cloud_vol)

    # 4. Bridge Deck, Concrete Tower, Symmetric Fan Cables & Streetlamps
    mat_asphalt = build_wet_asphalt_material()
    mat_concrete = make_brushed_concrete_material()
    mat_steel = make_pbr_metal("BridgeFanSteelCable", (0.86, 0.82, 0.74, 1.0), rough=0.18, metal=0.94, coat=0.35, aniso=0.65)
    mat_lamp = make_emissive_material("BridgeAmberLamp", (1.0, 0.72, 0.30), strength=15.0)
    mat_stripe = make_pbr_metal("BridgePaintStripe", (0.92, 0.86, 0.68, 1.0), rough=0.34, metal=0.05, coat=0.25)
    mat_guard_led = make_emissive_material("BridgeWarmGuardLED", (1.0, 0.74, 0.34), strength=2.6)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 8.2))
    deck = bpy.context.active_object
    deck.scale = (320.0, 14.4, 1.25)
    bpy.ops.object.transform_apply(scale=True)
    deck.parent = root
    deck.data.materials.append(mat_asphalt)

    for sy in (-7.0, 7.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, sy, 9.15))
        bar = bpy.context.active_object
        bar.scale = (320.0, 0.48, 0.72)
        bpy.ops.object.transform_apply(scale=True)
        bar.parent = root
        bar.data.materials.append(mat_concrete)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, sy * 0.94, 9.38))
        led = bpy.context.active_object
        led.scale = (320.0, 0.06, 0.06)
        led.parent = root
        led.data.materials.append(mat_guard_led)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.0, 8.84))
    cl = bpy.context.active_object
    cl.scale = (320.0, 0.16, 0.02)
    cl.parent = root
    cl.data.materials.append(mat_stripe)

    for dx in range(-140, 142, 10):
        for dy in (-3.5, 3.5):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(dx, dy, 8.84))
            dl = bpy.context.active_object
            dl.scale = (4.4, 0.12, 0.02)
            dl.parent = root
            dl.data.materials.append(mat_stripe)

    # Landmark Diamond Single Tower (x = -26) with bevels & pier foundation
    tx = -26.0
    for ty_sign in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, ty_sign * 7.4, 27.5), rotation=(ty_sign * 0.105, 0, 0))
        leg = bpy.context.active_object
        leg.scale = (3.2, 2.1, 56.0)
        bpy.ops.object.transform_apply(scale=True)
        bv = leg.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.14
        bv.segments = 2
        leg.parent = root
        leg.data.materials.append(mat_concrete)
        smooth_shade(leg, split_deg=30)

    # Underwater pier pile foundation under tower
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, 0, 3.0))
    pier = bpy.context.active_object
    pier.scale = (7.2, 20.5, 6.5)
    bpy.ops.object.transform_apply(scale=True)
    pier.parent = root
    pier.data.materials.append(mat_concrete)

    for tz, tw in [(52.5, 8.4), (37.0, 12.2), (6.8, 17.5)]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, 0, tz))
        beam = bpy.context.active_object
        beam.scale = (2.8, tw, 2.2)
        bpy.ops.object.transform_apply(scale=True)
        bv = beam.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.10
        bv.segments = 2
        beam.parent = root
        beam.data.materials.append(mat_concrete)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.45, location=(tx, 0, 54.6))
    tl_top = bpy.context.active_object
    tl_top.parent = root
    tl_top.data.materials.append(mat_lamp)

    # Symmetric 11 pairs of fan stay cables + steel anchor blisters
    for side_x in (-1, 1):
        for k in range(1, 12):
            ax = tx + side_x * (k * 6.4)
            az = 9.45
            top_z = 30.0 + k * 2.10
            for side_y in (-7.0, 7.0):
                p0 = Vector((tx, side_y * 0.70, top_z))
                p1 = Vector((ax, side_y, az))
                mid = (p0 + p1) * 0.5
                vec = p1 - p0
                bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.055, depth=vec.length, location=mid)
                cab = bpy.context.active_object
                cab.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
                cab.parent = root
                cab.data.materials.append(mat_steel)
                smooth_shade(cab)

                # Deck anchor collar
                bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.12, depth=0.35, location=p1)
                anc = bpy.context.active_object
                anc.rotation_euler = cab.rotation_euler
                anc.parent = root
                anc.data.materials.append(mat_concrete)

    # Far-side architectural streetlamps (+7.0)
    for lx in range(-120, 125, 24):
        if abs(lx - tx) < 8:
            continue
        sy = 7.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.075, depth=6.0, location=(lx, sy, 12.3))
        pole = bpy.context.active_object
        pole.parent = root
        pole.data.materials.append(mat_concrete)
        smooth_shade(pole)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, sy - 0.85, 15.35), rotation=(0.14, 0, 0))
        arm = bpy.context.active_object
        arm.scale = (0.09, 1.85, 0.08)
        arm.parent = root
        arm.data.materials.append(mat_concrete)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, sy - 1.65, 15.36))
        lamp_pad = bpy.context.active_object
        lamp_pad.scale = (0.34, 0.62, 0.06)
        lamp_pad.parent = root
        lamp_pad.data.materials.append(mat_lamp)

        if -40 <= lx <= 65:
            bpy.ops.object.light_add(type="POINT", location=(lx, sy - 1.65, 14.8))
            pl = bpy.context.active_object
            pl.parent = root
            pl.data.energy = 1250.0
            pl.data.color = (1.0, 0.72, 0.34)
            pl.data.shadow_soft_size = 1.2

    # 5. Subdivided Smart Coupe with rotating 5-spoke wheels
    car, wheel_hubs = build_aerodynamic_coupe(root)

    # 6. Four Crisp Translucent Converging Sky Satellite Beams locked onto moving coupe GNSS pod
    beam_specs = [
        ("GodRay_Cyan1", (-48, 44, 108), (0.24, 0.88, 1.0),  4.8),
        ("GodRay_Gold1", (-12, 54, 114), (1.00, 0.78, 0.32), 4.2),
        ("GodRay_Cyan2", ( 26, 48, 110), (0.30, 0.92, 1.0),  4.8),
        ("GodRay_Gold2", ( 62, 36, 102), (1.00, 0.74, 0.26), 4.2),
    ]
    beams = []
    for bname, src_pos, col, strength in beam_specs:
        mat_beam = bpy.data.materials.new(f"{bname}_Mat")
        mat_beam.use_nodes = True
        ntb = mat_beam.node_tree
        ntb.nodes.clear()
        out_b = ntb.nodes.new("ShaderNodeOutputMaterial")
        mix_b = ntb.nodes.new("ShaderNodeMixShader")
        tr_b = ntb.nodes.new("ShaderNodeBsdfTransparent")
        em_b = ntb.nodes.new("ShaderNodeEmission")
        em_b.inputs["Color"].default_value = (*col, 1.0)
        em_b.inputs["Strength"].default_value = strength
        ntb.links.new(tr_b.outputs["BSDF"], mix_b.inputs[1])
        ntb.links.new(em_b.outputs["Emission"], mix_b.inputs[2])
        ntb.links.new(mix_b.outputs["Shader"], out_b.inputs["Surface"])

        lw_b = ntb.nodes.new("ShaderNodeLayerWeight")
        lw_b.inputs["Blend"].default_value = 0.50
        inv_b = ntb.nodes.new("ShaderNodeMath")
        inv_b.operation = "SUBTRACT"
        inv_b.inputs[0].default_value = 1.0
        ntb.links.new(lw_b.outputs["Facing"], inv_b.inputs[1])

        pow_b = ntb.nodes.new("ShaderNodeMath")
        pow_b.operation = "POWER"
        pow_b.inputs[1].default_value = 2.5
        ntb.links.new(inv_b.outputs["Value"], pow_b.inputs[0])

        fac_b = ntb.nodes.new("ShaderNodeMath")
        fac_b.operation = "MULTIPLY"
        fac_b.inputs[1].default_value = 0.42
        ntb.links.new(pow_b.outputs["Value"], fac_b.inputs[0])
        ntb.links.new(fac_b.outputs["Value"], mix_b.inputs["Fac"])

        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.16, radius2=3.10, depth=1.0, location=(0, 0, 0.5))
        cone = bpy.context.active_object
        cone.name = bname
        bpy.ops.object.transform_apply(location=True)
        cone.visible_shadow = False
        cone.parent = car
        cone.location = (-0.30, 0.0, 1.44)
        cone.data.materials.append(mat_beam)
        smooth_shade(cone)
        beams.append((cone, Vector(src_pos)))

    return root, car, wheel_hubs, beams


def render_act05_bridge(args):
    """Act 5 (92-116s, 720 frames): Unbroken single-take dive from MEO constellation through volumetric sunset clouds to cross-sea bridge & cruising coupe."""
    print("=== Building Act 05 Cycles: Constellation -> Volumetric Clouds -> Wet Bridge & Coupe ===")
    clear_scene()
    scene = bpy.context.scene
    configure_cinema_cycles(
        scene,
        samples=args.samples,
        res_scale=args.res_scale,
        exposure=-0.98,
        glare_thresh=1.02,
        glare_mix=-0.82,
        vignette_amt=0.11,
        quality=args.quality,
        volume_bounces=0,
    )

    total_frames = 720
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Dynamic Space-to-GoldenHour World
    world = bpy.data.worlds.new("SpaceToGoldenHourWorld_Cycles")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc_w = nt.nodes.new("ShaderNodeTexCoord")

    # (A) Space branch
    sep_w = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc_w.outputs["Generated"], sep_w.inputs["Vector"])
    z_m = nt.nodes.new("ShaderNodeMapRange")
    z_m.clamp = True
    z_m.inputs["From Min"].default_value = -0.5
    z_m.inputs["From Max"].default_value = 0.75
    nt.links.new(sep_w.outputs["Z"], z_m.inputs["Value"])

    sp_ramp = nt.nodes.new("ShaderNodeValToRGB")
    sp_ramp.color_ramp.elements[0].position = 0.0
    sp_ramp.color_ramp.elements[0].color = (0.022, 0.062, 0.185, 1.0)
    sp_ramp.color_ramp.elements[1].position = 1.0
    sp_ramp.color_ramp.elements[1].color = (0.060, 0.145, 0.325, 1.0)
    nt.links.new(z_m.outputs["Result"], sp_ramp.inputs["Fac"])

    st_v = nt.nodes.new("ShaderNodeTexVoronoi")
    st_v.inputs["Scale"].default_value = 260.0
    nt.links.new(tc_w.outputs["Generated"], st_v.inputs["Vector"])
    st_r = nt.nodes.new("ShaderNodeValToRGB")
    st_r.color_ramp.elements[0].position = 0.0
    st_r.color_ramp.elements[0].color = (1.6, 1.5, 1.3, 1.0)
    st_r.color_ramp.elements[1].position = 0.055
    st_r.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(st_v.outputs["Distance"], st_r.inputs["Fac"])

    sp_add, f_spa, a_spa, b_spa, res_spa = make_mix_rgba(nt.nodes, "ADD")
    f_spa.default_value = 0.90
    nt.links.new(sp_ramp.outputs["Color"], a_spa)
    nt.links.new(st_r.outputs["Color"], b_spa)

    # (B) Poly Haven Belfast Sunset HDRI branch with hue-preserving Reinhard soft compression
    hdri_p = find_optional_asset("hdri_belfast_sunset_puresky_2k.hdr", "hdri_evening_road_01_puresky_2k.hdr")
    if hdri_p:
        mp_w = nt.nodes.new("ShaderNodeMapping")
        mp_w.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(108.0))
        nt.links.new(tc_w.outputs["Generated"], mp_w.inputs["Vector"])
        env_t = nt.nodes.new("ShaderNodeTexEnvironment")
        env_t.image = bpy.data.images.load(hdri_p, check_existing=True)
        try:
            env_t.image.colorspace_settings.name = "Linear Rec.709"
        except Exception:
            pass
        nt.links.new(mp_w.outputs["Vector"], env_t.inputs["Vector"])

        hdr_len = nt.nodes.new("ShaderNodeVectorMath")
        hdr_len.operation = "LENGTH"
        nt.links.new(env_t.outputs["Color"], hdr_len.inputs[0])
        hdr_den = nt.nodes.new("ShaderNodeMath")
        hdr_den.operation = "ADD"
        hdr_den.inputs[1].default_value = 1.0
        nt.links.new(hdr_len.outputs["Value"], hdr_den.inputs[0])
        hdr_gain = nt.nodes.new("ShaderNodeMath")
        hdr_gain.operation = "DIVIDE"
        hdr_gain.inputs[0].default_value = 1.65
        nt.links.new(hdr_den.outputs["Value"], hdr_gain.inputs[1])
        hdr_soft = nt.nodes.new("ShaderNodeVectorMath")
        hdr_soft.operation = "SCALE"
        nt.links.new(env_t.outputs["Color"], hdr_soft.inputs[0])
        nt.links.new(hdr_gain.outputs["Value"], hdr_soft.inputs["Scale"])
        sunset_out = hdr_soft.outputs["Vector"]
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_disc = True
        sky.sun_elevation = math.radians(6.5)
        sky.sun_rotation = math.radians(145.0)
        sunset_out = sky.outputs["Color"]

    mix_world, f_mw, a_mw, b_mw, res_mw = make_mix_rgba(nt.nodes, "MIX")
    nt.links.new(res_spa, a_mw)
    nt.links.new(sunset_out, b_mw)
    nt.links.new(res_mw, bg.inputs["Color"])

    f_mw.default_value = 0.0
    f_mw.keyframe_insert("default_value", frame=1)
    f_mw.keyframe_insert("default_value", frame=225)
    f_mw.default_value = 1.0
    f_mw.keyframe_insert("default_value", frame=285)

    bg.inputs["Strength"].default_value = 1.55
    bg.inputs["Strength"].keyframe_insert("default_value", frame=1)
    bg.inputs["Strength"].keyframe_insert("default_value", frame=225)
    bg.inputs["Strength"].default_value = 1.15
    bg.inputs["Strength"].keyframe_insert("default_value", frame=265)
    bg.inputs["Strength"].default_value = 0.96
    bg.inputs["Strength"].keyframe_insert("default_value", frame=315)
    bg.inputs["Strength"].default_value = 0.62
    bg.inputs["Strength"].keyframe_insert("default_value", frame=460)
    bg.inputs["Strength"].keyframe_insert("default_value", frame=720)

    # Low-angle 3200K golden sunset sun (ramps up by f260 to rim-light the volumetric clouds!)
    sun_dir = Vector((0.52, 0.84, 0.16)).normalized()
    bpy.ops.object.light_add(type="SUN", location=(40, 80, 18))
    sun_l = bpy.context.active_object
    sun_l.data.color = (1.0, 0.66, 0.32)
    sun_l.data.angle = math.radians(1.6)
    sun_l.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()
    sun_l.data.energy = 0.0
    sun_l.data.keyframe_insert("energy", frame=1)
    sun_l.data.keyframe_insert("energy", frame=215)
    sun_l.data.energy = 6.8
    sun_l.data.keyframe_insert("energy", frame=265)
    sun_l.data.energy = 6.2
    sun_l.data.keyframe_insert("energy", frame=315)
    sun_l.data.energy = 5.4
    sun_l.data.keyframe_insert("energy", frame=460)

    # Orbital sunlight (f1..240)
    earth_sun = Vector((0.72, -0.58, 0.36)).normalized()
    bpy.ops.object.light_add(type="SUN", location=(25, -45, 75))
    orb_sun = bpy.context.active_object
    orb_sun.data.color = (1.0, 0.94, 0.84)
    orb_sun.data.energy = 5.6
    orb_sun.rotation_euler = earth_sun.to_track_quat("Z", "Y").to_euler()
    orb_sun.data.keyframe_insert("energy", frame=1)
    orb_sun.data.keyframe_insert("energy", frame=235)
    orb_sun.data.energy = 0.0
    orb_sun.data.keyframe_insert("energy", frame=290)

    # Cool blue twilight sky fill for bridge shadows
    bpy.ops.object.light_add(type="SUN", location=(-30, -50, 70))
    fill_l = bpy.context.active_object
    fill_l.data.color = (0.34, 0.64, 1.0)
    fill_l.rotation_euler = (math.radians(52), 0, math.radians(-145))
    fill_l.data.energy = 0.0
    fill_l.data.keyframe_insert("energy", frame=1)
    fill_l.data.keyframe_insert("energy", frame=230)
    fill_l.data.energy = 1.75
    fill_l.data.keyframe_insert("energy", frame=315)
    fill_l.data.energy = 1.40
    fill_l.data.keyframe_insert("energy", frame=460)

    # Region A (z = +58): 8K Earth + 3-plane 18-sat Walker MEO Constellation
    earth_root, earth_surf, earth_clouds, _, _ = build_earth_system(
        sun_dir_vec=earth_sun,
        radius=16.5,
        center=(0.0, 14.0, 58.0),
        name_prefix="Act05_Earth",
    )
    earth_surf.rotation_euler = (math.radians(18), math.radians(-10), math.radians(150))
    earth_clouds.rotation_euler = (math.radians(18), math.radians(-10), math.radians(154))
    earth_surf.keyframe_insert("rotation_euler", frame=1)
    earth_surf.rotation_euler.z += math.radians(18)
    earth_surf.keyframe_insert("rotation_euler", frame=360)

    orb_mats = [
        make_emissive_material("Plane1_Gold", (1.0, 0.76, 0.30), 2.4),
        make_emissive_material("Plane2_Cyan", (0.24, 0.80, 1.0), 2.4),
        make_emissive_material("Plane3_Amber", (0.98, 0.66, 0.32), 2.2),
    ]
    for p_idx in range(3):
        raan = p_idx * (math.pi * 2.0 / 3.0)
        plane_empty = bpy.data.objects.new(f"OrbPlane_{p_idx}", None)
        bpy.context.collection.objects.link(plane_empty)
        plane_empty.parent = earth_root
        plane_empty.rotation_euler = (math.radians(55), 0, raan)

        bpy.ops.curve.primitive_bezier_circle_add(radius=24.6, location=(0, 0, 0))
        ring = bpy.context.active_object
        ring.parent = plane_empty
        ring.data.resolution_u = 128
        ring.data.bevel_depth = 0.048
        ring.data.materials.append(orb_mats[p_idx])

        for s_idx in range(6):
            ang = (s_idx / 6.0) * math.pi * 2.0 + p_idx * 0.35
            s_obj = build_beidou_satellite_boxbus(f"ConstSat_{p_idx}_{s_idx}", scale=0.34, detailed=False)
            s_obj.parent = plane_empty
            s_obj.location = (math.cos(ang) * 24.6, math.sin(ang) * 24.6, 0.0)
            s_obj.rotation_euler = (0, 0, ang + math.pi * 0.5)

        plane_empty.keyframe_insert("rotation_euler", frame=1)
        plane_empty.rotation_euler.z = raan + math.radians(24)
        plane_empty.keyframe_insert("rotation_euler", frame=360)

    # Region C (z = -120): Bridge + Coupe + 4 Sky Beams (car NEVER vanishes!)
    bridge_root, car, wheel_hubs, beams = build_golden_hour_bridge_world(scene, z_base=-120.0)

    car.location = (-48.0, -2.1, 8.84)
    car.keyframe_insert("location", frame=300)
    car.location = (54.0, -2.1, 8.84)
    car.keyframe_insert("location", frame=total_frames)
    set_all_keyframes_linear(car)

    # Physically rotate all 4 5-spoke wheels with +102.0m travel distance (R=0.405m)
    wheel_rot_total = 102.0 / 0.405
    for hub in wheel_hubs:
        hub.rotation_euler = (0.0, 0.0, 0.0)
        hub.keyframe_insert("rotation_euler", frame=300)
        hub.rotation_euler = (0.0, wheel_rot_total, 0.0)
        hub.keyframe_insert("rotation_euler", frame=total_frames)
        set_all_keyframes_linear(hub)

    # Keep 4 sky beams locked tightly onto moving coupe's roof GNSS pod every 2 frames
    for f in range(300, total_frames + 1, 2):
        frac = (f - 300) / max(1, total_frames - 300)
        cx = -48.0 + frac * 102.0
        car_top = Vector((cx - 0.30, -2.1, 10.28))
        for cone, src_pos in beams:
            vec = src_pos - car_top
            cone.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
            cone.scale = (1.0, 1.0, vec.length)
            cone.keyframe_insert("rotation_euler", frame=f)
            cone.keyframe_insert("scale", frame=f)

    # Proven single-take camera trajectory
    cam_target = bpy.data.objects.new("CamTarget_Act05", None)
    bpy.context.collection.objects.link(cam_target)

    bpy.ops.object.camera_add(location=(-14, -52, 46))
    cam = bpy.context.active_object
    scene.camera = cam
    cam.data.lens = 35.0
    cam.data.clip_start = 0.2
    cam.data.clip_end = 1000.0

    track = cam.constraints.new(type="TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam_keys = [
        (1,   (-14.0, -52.0,   46.0), (  0.0,  14.0,   58.0), 36.0),
        (140, (  6.0, -49.0,   50.0), (  0.0,  14.0,   58.0), 36.0),
        (235, ( 10.0, -38.0,   26.0), ( -8.0,  10.0,   -4.0), 30.0),
        (315, (-12.0, -38.0,  -82.0), (-26.0,   0.0, -108.0), 28.0),
        (390, (-10.0, -14.0, -107.4), (-22.0,  -1.8, -110.0), 28.0),
        (480, (  6.0,  -8.2, -109.6), ( -5.0,  -1.8, -110.2), 28.0),
        (555, ( 24.5,  -7.6, -109.8), ( 12.5,  -1.8, -110.2), 28.0),
        (650, ( 47.0,  -8.0, -109.6), ( 35.5,  -1.8, -110.2), 28.0),
        (720, ( 63.0,  -8.8, -109.2), ( 52.5,  -1.8, -110.2), 28.0),
    ]
    for f, cloc, tloc, lens in cam_keys:
        cam.location = cloc
        cam.keyframe_insert("location", frame=f)
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
        cam_target.location = tloc
        cam_target.keyframe_insert("location", frame=f)
    set_all_keyframes_bezier(cam)
    set_all_keyframes_bezier(cam_target)

    out_dir = resolve_act_out_dir(args, "act05_bridge")
    os.makedirs(out_dir, exist_ok=True)
    render_sequence(scene, out_dir, args, preview_frames=[90, 265, 340, 555])


def resolve_act_out_dir(args, act_folder):
    base = os.path.abspath(args.out_dir) if args.out_dir else DEFAULT_RENDERS_DIR
    if args.out_dir and args.act != "all":
        leaf = os.path.basename(os.path.normpath(base)).lower()
        if leaf.startswith(("act02", "act05", "orbit", "bridge")):
            return base
    return os.path.join(base, act_folder)


def render_sequence(scene, out_dir, args, preview_frames):
    if args.frames:
        explicit = [int(x.strip()) for x in args.frames.split(",") if x.strip()]
        for f in explicit:
            if scene.frame_start <= f <= scene.frame_end:
                scene.frame_set(f)
                scene.render.filepath = os.path.join(out_dir, f"f{f:04d}.jpg")
                bpy.ops.render.render(write_still=True)
                print(f"[frames] rendered {scene.render.filepath}", flush=True)
        return

    if args.preview:
        prev_dir = os.path.join(out_dir, "_preview")
        os.makedirs(prev_dir, exist_ok=True)
        for f in preview_frames:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(prev_dir, f"f{f:04d}.jpg")
            bpy.ops.render.render(write_still=True)
            print(f"[preview] rendered {scene.render.filepath}", flush=True)
    else:
        f_start = args.start if args.start > 0 else scene.frame_start
        f_end = args.end if args.end > 0 else scene.frame_end
        for f in range(f_start, f_end + 1, max(1, args.step)):
            out_path = os.path.join(out_dir, f"f{f:04d}.jpg")
            if os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
                continue
            scene.frame_set(f)
            scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            if f % 30 == 0 or f == f_end:
                print(f"[render] {os.path.basename(out_dir)} frame {f}/{f_end}", flush=True)


def main():
    global ASSETS_DIR
    args = parse_args()
    if args.assets_dir:
        ASSETS_DIR = os.path.abspath(args.assets_dir)
    if args.act in ("2", "all"):
        render_act02_orbit(args)
    if args.act in ("5", "all"):
        render_act05_bridge(args)
    print("build_space_3d_cycles.py finished cleanly.")


if __name__ == "__main__":
    main()
