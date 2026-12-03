#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Act 1 (6-22s, 480 frames @ 30fps -> 60fps via RIFE v4.25):
Rain-Soaked Urban Canyon & Sports Coupe — Blender 4.2 LTS Cycles CUDA/OptiX Generator.

100% Math Contract Parity with `02-工程中间产物(Workspace)/src/scenes/scene01_street_v2.js`:
  - Coordinate transform: Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b)
    => Blender (x_b, y_b, z_b) = (x_t, -z_t, y_t)
  - Car trajectory: carZ_t = -62.0 + t * 6.95  =>  car_y_b = 62.0 - t * 6.95
    (passes roadside observer at x=6.2, y_b=+12.0 around t=7.2s, drives continuously through t=16.0s)
  - 3-stage camera trajectory (scene01_street_v2.js lines 861-876, fov=46 -> 62)

CLI:
  blender -b -P build_street_cycles.py -- --out <dir> --assets-dir <dir> --samples 96 [--preview] [--frames 60,180,300,420] [--start 1] [--end 480] [--engine CYCLES]
"""

import argparse
import glob
import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

FPS = 30
TOTAL_FRAMES = 480
DURATION_SEC = 16.0
PREVIEW_FRAMES = [60, 180, 300, 420]


def resolve_project_root():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(script_dir, "..", ".."))


def resolve_default_assets_dir():
    root = resolve_project_root()
    candidates = [
        os.path.join(root, "01-输入素材库(Inputs)", "assets"),
        os.path.join(os.getcwd(), "01-输入素材库(Inputs)", "assets"),
        os.path.join(os.getcwd(), "assets"),
    ]
    for c in candidates:
        if os.path.isdir(c):
            return os.path.abspath(c)
    return os.path.abspath(candidates[0])


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    root = resolve_project_root()
    default_out = os.path.join(root, "01-输入素材库(Inputs)", "blender_renders", "act01_street_cycles")
    parser = argparse.ArgumentParser(description="Act 1 Rain-Soaked Urban Avenue (Blender 4.2 Cycles GPU)")
    parser.add_argument("--out", default=default_out, help="Output frame directory")
    parser.add_argument("--assets-dir", default="", help="Path to 01-输入素材库(Inputs)/assets")
    parser.add_argument("--samples", type=int, default=48, help="Cycles samples per frame")
    parser.add_argument("--preview", action="store_true", help="Render 4 hero preview frames (60,180,300,420)")
    parser.add_argument("--frames", default="", help="Comma-separated frame override")
    parser.add_argument("--start", type=int, default=1, help="Start frame (1-480)")
    parser.add_argument("--end", type=int, default=TOTAL_FRAMES, help="End frame (1-480)")
    parser.add_argument("--engine", default="CYCLES", help="Render engine (CYCLES)")
    parser.add_argument("--device", default="AUTO", choices=["AUTO", "OPTIX", "CUDA", "CPU"], help="Compute device")
    parser.add_argument("--quality", type=int, default=95, help="JPEG quality")
    parser.add_argument("--res-scale", type=int, default=100, help="Resolution percentage")
    return parser.parse_args(argv)


def find_asset(assets_dir, *patterns):
    for pat in patterns:
        direct = os.path.join(assets_dir, pat)
        if os.path.isfile(direct):
            return direct
        matches = sorted(glob.glob(os.path.join(assets_dir, pat)))
        for m in matches:
            if os.path.isfile(m):
                return m
    return None


def find_car_glb(assets_dir):
    root = resolve_project_root()
    candidates = [
        os.path.join(assets_dir, "CarConcept.glb"),
        os.path.join(os.path.dirname(assets_dir), "vehicle_models", "CarConcept", "CarConcept.glb"),
        os.path.join(root, "01-输入素材库(Inputs)", "vehicle_models", "CarConcept", "CarConcept.glb"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def load_img(path, colorspace="sRGB"):
    if not path or not os.path.isfile(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


# ---------------------------------------------------------------------------
# 1. Exact Math Contract (matching scene01_street_v2.js & palette.js)
# ---------------------------------------------------------------------------
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def to_blender(xt, yt, zt):
    """Three.js (x_t, y_t, z_t) = Blender (x_b, z_b, -y_b) => Blender = (x_t, -z_t, y_t)."""
    return Vector((xt, -zt, yt))


def cubic_bezier(p1x, p1y, p2x, p2y):
    cx = 3.0 * p1x
    bx = 3.0 * (p2x - p1x) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * p1y
    by = 3.0 * (p2y - p1y) - cy
    ay = 1.0 - cy - by

    def sample_x(u):
        return ((ax * u + bx) * u + cx) * u

    def sample_y(u):
        return ((ay * u + by) * u + cy) * u

    def deriv_x(u):
        return (3.0 * ax * u + 2.0 * bx) * u + cx

    def eval_fn(t):
        x = clamp(t)
        if x <= 0.0:
            return 0.0
        if x >= 1.0:
            return 1.0
        u = x
        for _ in range(6):
            dx = sample_x(u) - x
            d = deriv_x(u)
            if abs(dx) < 1e-6 or abs(d) < 1e-6:
                break
            u = clamp(u - dx / d)
        lo, hi = 0.0, 1.0
        if abs(sample_x(u) - x) > 1e-4:
            u = x
            for _ in range(12):
                sx = sample_x(u)
                if abs(sx - x) < 1e-5:
                    break
                if x > sx:
                    lo = u
                else:
                    hi = u
                u = 0.5 * (lo + hi)
        return sample_y(u)

    return eval_fn


ease_luxury = cubic_bezier(0.16, 1.0, 0.3, 1.0)


def ease_in_out_cubic(t):
    u = clamp(t)
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) * 0.5


def eval_car_z_three(t):
    return -62.0 + t * 6.95


def eval_camera_contract(t):
    car_z_t = eval_car_z_three(t)
    if t < 8.5:
        p = ease_luxury(t / 8.5)
        cam_t = (lerp(2.4, 6.2, p), lerp(2.35, 4.2, p), lerp(11.5, 4.5, p))
        focus_z_t = clamp(car_z_t + 1.4, -34.0, -2.0)
        tgt_t = (0.0, 1.05, focus_z_t)
        fov = 46.0
    elif t < 13.5:
        p = ease_in_out_cubic((t - 8.5) / 5.0)
        cam_t = (lerp(6.2, 8.6, p), lerp(4.2, 10.8, p), lerp(4.5, 18.0, p))
        tgt_t = (0.0, lerp(1.05, 1.25, p), lerp(-2.0, 24.0, p))
        fov = 46.0
    else:
        p = ease_in_out_cubic((t - 13.5) / 2.5)
        cam_t = (lerp(8.6, 0.0, p), lerp(10.8, 34.0, p), lerp(18.0, -24.0, p))
        tgt_t = (0.0, lerp(1.25, 118.0, p), lerp(24.0, -90.0, p))
        fov = lerp(46.0, 62.0, p)
    return to_blender(*cam_t), to_blender(*tgt_t), fov


# ---------------------------------------------------------------------------
# 2. Cycles GPU Configuration & Compositor
# ---------------------------------------------------------------------------
def configure_cycles_gpu(scene, args):
    scene.render.engine = args.engine
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = args.res_scale
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.35

    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = args.quality
    scene.render.image_settings.color_mode = "RGB"

    if args.engine == "CYCLES":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        chosen_backend = "CPU"
        enabled_devs = []
        dev_order = [] if args.device == "CPU" else (["OPTIX", "CUDA"] if args.device == "AUTO" else [args.device])
        for backend in dev_order:
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                gpu_devs = [d for d in prefs.devices if d.type in ("OPTIX", "CUDA")]
                if gpu_devs:
                    for d in prefs.devices:
                        d.use = d.type in ("OPTIX", "CUDA")
                    chosen_backend = backend
                    enabled_devs = [d.name for d in gpu_devs]
                    break
            except Exception:
                continue

        if chosen_backend in ("OPTIX", "CUDA"):
            scene.cycles.device = "GPU"
        else:
            prefs.compute_device_type = "NONE"
            scene.cycles.device = "CPU"
            enabled_devs = ["CPU"]

        cy = scene.cycles
        cy.samples = args.samples
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.035
        cy.use_denoising = True
        cy.denoiser = "OPENIMAGEDENOISE"
        if hasattr(cy, "denoising_input_passes"):
            cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        if hasattr(cy, "denoising_use_gpu"):
            cy.denoising_use_gpu = (chosen_backend in ("OPTIX", "CUDA"))

        cy.max_bounces = 6
        cy.diffuse_bounces = 2
        cy.glossy_bounces = 3
        cy.transmission_bounces = 6
        cy.transparent_max_bounces = 8
        cy.volume_bounces = 0
        if hasattr(cy, "volume_step_rate"):
            cy.volume_step_rate = 2.5
        if hasattr(cy, "volume_max_steps"):
            cy.volume_max_steps = 128
        cy.sample_clamp_direct = 10.0
        cy.sample_clamp_indirect = 4.0
        print(f"[build_street_cycles] Cycles backend={chosen_backend} devices={enabled_devs} samples={args.samples}")

    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.50
    scene.view_settings.gamma = 1.0


def setup_compositor(scene):
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 1.05
    glare.mix = -0.68
    glare.size = 7

    # Subtle Teal-Orange balance + shadow floor so dark_ratio < 3% & mean_luma 65-115
    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (1.028, 1.042, 1.056)
    cb.gamma = (1.10, 1.14, 1.18)
    cb.gain = (1.02, 1.005, 0.98)

    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.90
    mask.height = 0.88
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.use_relative = True
    blur.factor_x = 24.0
    blur.factor_y = 24.0
    nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])

    vig_map = nt.nodes.new("CompositorNodeMapRange")
    vig_map.use_clamp = True
    vig_map.inputs["From Min"].default_value = 0.0
    vig_map.inputs["From Max"].default_value = 1.0
    vig_map.inputs["To Min"].default_value = 0.88
    vig_map.inputs["To Max"].default_value = 1.0
    nt.links.new(blur.outputs["Image"], vig_map.inputs["Value"])

    vig_mix = nt.nodes.new("CompositorNodeMixRGB")
    vig_mix.blend_type = "MULTIPLY"
    vig_mix.inputs["Fac"].default_value = 1.0

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], vig_mix.inputs[1])
    nt.links.new(vig_map.outputs["Value"], vig_mix.inputs[2])
    nt.links.new(vig_mix.outputs["Image"], comp.inputs["Image"])


# ---------------------------------------------------------------------------
# 3. Material & Geometry Helpers
# ---------------------------------------------------------------------------
def set_bsdf(bsdf, names, val):
    for n in (names if isinstance(names, (list, tuple)) else [names]):
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = val
            return bsdf.inputs[n]
    return None


def get_bsdf_input(bsdf, names):
    for n in (names if isinstance(names, (list, tuple)) else [names]):
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    return None


def smooth_shade(obj, split_deg=None):
    if obj.type == "MESH" and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True
        if split_deg is not None:
            es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
            es.use_edge_angle = True
            es.split_angle = math.radians(split_deg)


def make_pbr_mat(name, base_col, metallic=0.0, rough=0.35, coat=0.0, coat_rough=0.05, em_col=None, em_str=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf(bsdf, "Base Color", (*base_col[:3], 1.0))
    set_bsdf(bsdf, "Metallic", metallic)
    set_bsdf(bsdf, "Roughness", rough)
    set_bsdf(bsdf, "Coat Weight", coat)
    set_bsdf(bsdf, "Coat Roughness", coat_rough)
    if em_col is not None and em_str > 0.0:
        set_bsdf(bsdf, ["Emission Color", "Emission"], (*em_col[:3], 1.0))
        set_bsdf(bsdf, "Emission Strength", em_str)
    return mat


def make_emissive_mat(name, color, strength=4.0):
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


# ---------------------------------------------------------------------------
# 4. World Environment: Moody Teal Rain-Canyon Twilight + Night Street HDRI
# ---------------------------------------------------------------------------
def setup_rainy_twilight_world(scene, assets_dir):
    world = bpy.data.worlds.new("RainyUrbanTwilight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.52
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Teal twilight gradient matching f0120/f0360 urban canyon sky
    z_map = nt.nodes.new("ShaderNodeMapRange")
    z_map.clamp = True
    z_map.inputs["From Min"].default_value = -0.1
    z_map.inputs["From Max"].default_value = 0.75
    nt.links.new(sep.outputs["Z"], z_map.inputs["Value"])

    sky_ramp = nt.nodes.new("ShaderNodeValToRGB")
    sky_ramp.color_ramp.elements[0].position = 0.0
    sky_ramp.color_ramp.elements[0].color = (0.018, 0.088, 0.135, 1.0)
    m = sky_ramp.color_ramp.elements.new(0.42)
    m.color = (0.032, 0.165, 0.235, 1.0)
    sky_ramp.color_ramp.elements[-1].position = 1.0
    sky_ramp.color_ramp.elements[-1].color = (0.012, 0.052, 0.095, 1.0)
    nt.links.new(z_map.outputs["Result"], sky_ramp.inputs["Fac"])

    # Subtle rainy overcast cloud variation in upper sky (visible in Stage 3 upward pan)
    cloud_noise = nt.nodes.new("ShaderNodeTexNoise")
    cloud_noise.inputs["Scale"].default_value = 4.2
    cloud_noise.inputs["Detail"].default_value = 6.0
    cloud_noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Generated"], cloud_noise.inputs["Vector"])

    cloud_mix = nt.nodes.new("ShaderNodeMix")
    cloud_mix.data_type = "RGBA"
    cloud_mix.inputs["Factor"].default_value = 0.38
    cloud_mix.inputs[7].default_value = (0.095, 0.32, 0.42, 1.0)
    nt.links.new(sky_ramp.outputs["Color"], cloud_mix.inputs[6])

    cloud_fac = nt.nodes.new("ShaderNodeMapRange")
    cloud_fac.clamp = True
    cloud_fac.inputs["From Min"].default_value = 0.35
    cloud_fac.inputs["From Max"].default_value = 0.75
    cloud_fac.inputs["To Min"].default_value = 0.0
    cloud_fac.inputs["To Max"].default_value = 0.42
    nt.links.new(cloud_noise.outputs["Fac"], cloud_fac.inputs["Value"])
    nt.links.new(cloud_fac.outputs["Result"], cloud_mix.inputs["Factor"])

    # Blend with Poly Haven night/street HDRI for crisp reflections on glass & car clearcoat
    hdri_path = find_asset(
        assets_dir,
        "hdri_modern_buildings_night_2k.hdr",
        "hdri_street_lamp_2k.hdr",
        "hdri_shanghai_bund_2k.hdr",
        "*modern_buildings_night*.hdr",
        "*shanghai*.hdr",
        "hdri_dikhololo_night_2k.hdr",
        "hdri_evening_road_01_puresky_2k.hdr",
    )
    hdri_img = load_img(hdri_path, "Linear Rec.709")
    if hdri_img is not None:
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = hdri_img
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(108.0))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.85
        hsv.inputs["Value"].default_value = 0.18
        nt.links.new(env.outputs["Color"], hsv.inputs["Color"])

        # Add subtle HDRI reflections over moody teal canyon gradient
        env_mix = nt.nodes.new("ShaderNodeMix")
        env_mix.data_type = "RGBA"
        env_mix.blend_type = "ADD"
        env_mix.inputs["Factor"].default_value = 0.35
        nt.links.new(cloud_mix.outputs[2], env_mix.inputs[6])
        nt.links.new(hsv.outputs["Color"], env_mix.inputs[7])
        nt.links.new(env_mix.outputs[2], bg.inputs["Color"])
        print(f"[build_street_cycles] Mounted HDRI: {os.path.basename(hdri_path)}")
    else:
        nt.links.new(cloud_mix.outputs[2], bg.inputs["Color"])


# ---------------------------------------------------------------------------
# 5. Wet Asphalt Avenue, Puddle Masks, Manholes, Sidewalks, Guardrails
# ---------------------------------------------------------------------------
def make_wet_asphalt_puddle_material(assets_dir):
    mat = bpy.data.materials.new("WetRainAsphaltPuddles")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.04)
    set_bsdf(bsdf, ["Specular IOR Level", "Specular"], 0.78)
    set_bsdf(bsdf, "Coat Roughness", 0.022)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.28, 0.28, 0.28)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_p = find_asset(assets_dir, "pbr_asphalt_05_diff_*.jpg", "pbr_asphalt_02_diff_*.jpg", "*asphalt*diff*.jpg")
    nor_p = find_asset(assets_dir, "pbr_asphalt_05_nor_*.jpg", "pbr_asphalt_02_nor_*.jpg", "*asphalt*nor*.jpg")
    rough_p = find_asset(assets_dir, "pbr_asphalt_05_rough_*.jpg", "pbr_asphalt_02_rough_*.jpg", "*asphalt*rough*.jpg")

    # Multi-scale puddle mask: large mirror pools + micro wet patches
    puddle_big = nt.nodes.new("ShaderNodeTexNoise")
    puddle_big.inputs["Scale"].default_value = 0.14
    puddle_big.inputs["Detail"].default_value = 6.0
    puddle_big.inputs["Roughness"].default_value = 0.54
    nt.links.new(tc.outputs["Object"], puddle_big.inputs["Vector"])

    puddle_med = nt.nodes.new("ShaderNodeTexNoise")
    puddle_med.inputs["Scale"].default_value = 0.62
    puddle_med.inputs["Detail"].default_value = 4.0
    puddle_med.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], puddle_med.inputs["Vector"])

    p_mix = nt.nodes.new("ShaderNodeMath")
    p_mix.operation = "MULTIPLY_ADD"
    p_mix.inputs[1].default_value = 0.72
    nt.links.new(puddle_big.outputs["Fac"], p_mix.inputs[0])

    p_med_s = nt.nodes.new("ShaderNodeMath")
    p_med_s.operation = "MULTIPLY"
    p_med_s.inputs[1].default_value = 0.28
    nt.links.new(puddle_med.outputs["Fac"], p_med_s.inputs[0])
    nt.links.new(p_med_s.outputs["Value"], p_mix.inputs[2])

    # puddle_mask = 1 inside puddles, 0 on damp coarse asphalt
    puddle_mask = nt.nodes.new("ShaderNodeMapRange")
    puddle_mask.interpolation_type = "SMOOTHSTEP"
    puddle_mask.clamp = True
    puddle_mask.inputs["From Min"].default_value = 0.42
    puddle_mask.inputs["From Max"].default_value = 0.56
    puddle_mask.inputs["To Min"].default_value = 0.0
    puddle_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(p_mix.outputs["Value"], puddle_mask.inputs["Value"])

    # Base color darkened slightly inside deep puddles
    if diff_p:
        idiff = nt.nodes.new("ShaderNodeTexImage")
        idiff.image = load_img(diff_p, "sRGB")
        nt.links.new(mp.outputs["Vector"], idiff.inputs["Vector"])
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.85
        hsv.inputs["Value"].default_value = 0.12
        nt.links.new(idiff.outputs["Color"], hsv.inputs["Color"])

        wet_darken = nt.nodes.new("ShaderNodeMix")
        wet_darken.data_type = "RGBA"
        wet_darken.inputs[7].default_value = (0.008, 0.012, 0.018, 1.0)
        nt.links.new(puddle_mask.outputs["Result"], wet_darken.inputs["Factor"])
        nt.links.new(hsv.outputs["Color"], wet_darken.inputs[6])
        nt.links.new(wet_darken.outputs[2], bsdf.inputs["Base Color"])
    else:
        set_bsdf(bsdf, "Base Color", (0.035, 0.042, 0.052, 1.0))

    # Coat weight: 0.35 on damp stone -> 1.0 on mirror puddles
    coat_map = nt.nodes.new("ShaderNodeMapRange")
    coat_map.clamp = True
    coat_map.inputs["To Min"].default_value = 0.35
    coat_map.inputs["To Max"].default_value = 1.0
    nt.links.new(puddle_mask.outputs["Result"], coat_map.inputs["Value"])
    nt.links.new(coat_map.outputs["Result"], bsdf.inputs["Coat Weight"])

    # Roughness: 0.36 on damp asphalt -> 0.018 mirror puddles
    r_puddle = nt.nodes.new("ShaderNodeMapRange")
    r_puddle.clamp = True
    r_puddle.inputs["To Min"].default_value = 0.38
    r_puddle.inputs["To Max"].default_value = 0.018
    nt.links.new(puddle_mask.outputs["Result"], r_puddle.inputs["Value"])

    if rough_p:
        irgh = nt.nodes.new("ShaderNodeTexImage")
        irgh.image = load_img(rough_p, "Non-Color")
        nt.links.new(mp.outputs["Vector"], irgh.inputs["Vector"])
        r_damp = nt.nodes.new("ShaderNodeMapRange")
        r_damp.clamp = True
        r_damp.inputs["From Min"].default_value = 0.0
        r_damp.inputs["From Max"].default_value = 1.0
        r_damp.inputs["To Min"].default_value = 0.18
        r_damp.inputs["To Max"].default_value = 0.44
        nt.links.new(irgh.outputs["Color"], r_damp.inputs["Value"])

        r_blend = nt.nodes.new("ShaderNodeMix")
        r_blend.data_type = "FLOAT"
        r_blend.inputs[3].default_value = 0.018
        nt.links.new(puddle_mask.outputs["Result"], r_blend.inputs["Factor"])
        nt.links.new(r_damp.outputs["Result"], r_blend.inputs[2])
        nt.links.new(r_blend.outputs[0], bsdf.inputs["Roughness"])
    else:
        nt.links.new(r_puddle.outputs["Result"], bsdf.inputs["Roughness"])

    # Flatten asphalt normal in deep puddles for crisp reflections
    if nor_p:
        inor = nt.nodes.new("ShaderNodeTexImage")
        inor.image = load_img(nor_p, "Non-Color")
        nt.links.new(mp.outputs["Vector"], inor.inputs["Vector"])
        n_strength = nt.nodes.new("ShaderNodeMapRange")
        n_strength.clamp = True
        n_strength.inputs["To Min"].default_value = 0.85
        n_strength.inputs["To Max"].default_value = 0.05
        nt.links.new(puddle_mask.outputs["Result"], n_strength.inputs["Value"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n_strength.outputs["Result"], nmap.inputs["Strength"])
        nt.links.new(inor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_wet_pavers_material(assets_dir):
    mat = bpy.data.materials.new("WetSidewalkPavers")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.04)
    set_bsdf(bsdf, "Coat Weight", 0.78)
    set_bsdf(bsdf, "Coat Roughness", 0.04)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_p = find_asset(assets_dir, "pbr_concrete_pavers_02_diff_*.jpg")
    nor_p = find_asset(assets_dir, "pbr_concrete_pavers_02_nor_*.jpg")
    rough_p = find_asset(assets_dir, "pbr_concrete_pavers_02_rough_*.jpg")

    if diff_p:
        idiff = nt.nodes.new("ShaderNodeTexImage")
        idiff.image = load_img(diff_p, "sRGB")
        nt.links.new(mp.outputs["Vector"], idiff.inputs["Vector"])
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Value"].default_value = 0.28
        nt.links.new(idiff.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        set_bsdf(bsdf, "Base Color", (0.09, 0.11, 0.14, 1.0))

    if rough_p:
        irgh = nt.nodes.new("ShaderNodeTexImage")
        irgh.image = load_img(rough_p, "Non-Color")
        nt.links.new(mp.outputs["Vector"], irgh.inputs["Vector"])
        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.clamp = True
        rmap.inputs["To Min"].default_value = 0.06
        rmap.inputs["To Max"].default_value = 0.34
        nt.links.new(irgh.outputs["Color"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        set_bsdf(bsdf, "Roughness", 0.18)

    if nor_p:
        inor = nt.nodes.new("ShaderNodeTexImage")
        inor.image = load_img(nor_p, "Non-Color")
        nt.links.new(mp.outputs["Vector"], inor.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.65
        nt.links.new(inor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def bm_add_box(bm, loc, dims, rot_euler=(0.0, 0.0, 0.0)):
    mat = Matrix.Translation(loc) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def bm_add_cyl(bm, loc, radius, depth, segs=12, rot_euler=(0.0, 0.0, 0.0)):
    mat = Matrix.Translation(loc) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth, matrix=mat)


def bm_add_sphere(bm, loc, radius, u_segs=12, v_segs=8):
    mat = Matrix.Translation(loc)
    bmesh.ops.create_uvsphere(bm, u_segments=u_segs, v_segments=v_segs, radius=radius, matrix=mat)


def finalize_bmesh_obj(name, bm, mat, parent=None, smooth=False, split_deg=None):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.data.materials.append(mat)
    if smooth:
        smooth_shade(obj, split_deg=split_deg)
    return obj


def build_avenue_roadway(assets_dir):
    road_root = bpy.data.objects.new("UrbanAvenue_Root", None)
    bpy.context.collection.objects.link(road_root)

    # Main 22m wide x 300m long wet asphalt road (y_b from -95 to +205)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=120, size=1.0, location=(0.0, 55.0, 0.0))
    road = bpy.context.active_object
    road.name = "WetAsphaltRoad"
    road.scale = (21.0, 300.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    road.parent = road_root
    road.data.materials.append(make_wet_asphalt_puddle_material(assets_dir))
    smooth_shade(road)

    mat_white_line = make_pbr_mat("RoadPaintWhite", (0.72, 0.76, 0.80), metallic=0.0, rough=0.22, coat=0.65)
    mat_amber_line = make_pbr_mat("RoadPaintAmber", (0.85, 0.56, 0.12), metallic=0.0, rough=0.24, coat=0.65)
    mat_curb = make_pbr_mat("WetGraniteCurb", (0.16, 0.19, 0.23), metallic=0.05, rough=0.28, coat=0.50)
    mat_walk = make_wet_pavers_material(assets_dir)
    mat_iron = make_pbr_mat("CastIronManhole", (0.14, 0.16, 0.18), metallic=0.88, rough=0.24, coat=0.45)
    mat_steel = make_pbr_mat("BrushedRailSteel", (0.55, 0.60, 0.66), metallic=0.92, rough=0.26)

    bm_white, bm_amber, bm_curb, bm_walk, bm_iron, bm_steel = (bmesh.new() for _ in range(6))

    for y in range(-84, 188, 8):
        for lx in (-4.2, 4.2):
            bm_add_box(bm_white, (lx, float(y), 0.008), (0.14, 3.4, 0.012))
    for cx in (-0.16, 0.16):
        bm_add_box(bm_amber, (cx, 55.0, 0.008), (0.11, 290.0, 0.012))
    for x in [-7.2, -5.6, -4.0, -2.4, -0.8, 0.8, 2.4, 4.0, 5.6, 7.2]:
        bm_add_box(bm_white, (x, -6.0, 0.009), (0.78, 2.6, 0.012))

    for sx in (-1, 1):
        bm_add_box(bm_curb, (sx * 10.15, 55.0, 0.11), (0.38, 300.0, 0.22))
        bm_add_box(bm_walk, (sx * 13.4, 55.0, 0.10), (6.2, 300.0, 0.20))

    for mx, my in [(0.35, -3.5), (-1.4, 14.0), (1.8, 32.0), (-0.6, 56.0)]:
        bm_add_cyl(bm_iron, (mx, my, 0.006), 0.48, 0.018, segs=32)

    for sx in (-1, 1):
        rail_x = sx * 10.48
        bm_add_box(bm_steel, (rail_x, 55.0, 0.92), (0.055, 280.0, 0.055))
        bm_add_box(bm_steel, (rail_x, 55.0, 0.56), (0.04, 280.0, 0.04))
        for py in range(-80, 185, 4):
            bm_add_cyl(bm_steel, (rail_x, float(py), 0.58), 0.032, 0.76, segs=10)

    finalize_bmesh_obj("RoadWhiteLines", bm_white, mat_white_line, road_root)
    finalize_bmesh_obj("RoadAmberLines", bm_amber, mat_amber_line, road_root)
    curb_obj = finalize_bmesh_obj("RoadCurbs", bm_curb, mat_curb, road_root)
    bv = curb_obj.modifiers.new("Bevel", "BEVEL"); bv.width = 0.03; bv.segments = 2
    finalize_bmesh_obj("Sidewalks", bm_walk, mat_walk, road_root)
    finalize_bmesh_obj("Manholes", bm_iron, mat_iron, road_root, smooth=True, split_deg=35)
    finalize_bmesh_obj("Guardrails", bm_steel, mat_steel, road_root, smooth=True, split_deg=35)

    return road_root


# ---------------------------------------------------------------------------
# 6. Detailed Architectural Glass Curtain-Wall Skyscrapers & Skybridges
# ---------------------------------------------------------------------------
def make_curtain_wall_glass_material(name, seed_offset=0.0, warm_ratio=0.72):
    """
    Rich procedural architectural curtain-wall shader for Cycles:
    - Real physical reflective glass (low roughness, clearcoat, IOR 1.52)
    - Recessed procedural lit office grid (warm 2800K amber / soft cream / cool cyan rooms)
      separated by dark anodized steel mullions & horizontal spandrel beams.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Coat Weight", 1.0)
    set_bsdf(bsdf, "Coat Roughness", 0.025)
    set_bsdf(bsdf, "IOR", 1.52)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (seed_offset * 1.7, seed_offset * 2.3, 0.0)
    mp.inputs["Scale"].default_value = (0.72, 0.72, 0.52)  # meters -> crisp ~1.4m bays x 1.9m panes
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Combine X+Y horizontally so all 4 building faces map uniformly in world meters
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
    add_xy = nt.nodes.new("ShaderNodeMath")
    add_xy.operation = "ADD"
    nt.links.new(sep.outputs["X"], add_xy.inputs[0])
    nt.links.new(sep.outputs["Y"], add_xy.inputs[1])

    comb_uv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(add_xy.outputs["Value"], comb_uv.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb_uv.inputs["Y"])

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.075
    brick.inputs["Mortar Smooth"].default_value = 0.01
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    brick.inputs["Color1"].default_value = (0.1, 0.1, 0.1, 1.0)
    brick.inputs["Color2"].default_value = (0.9, 0.9, 0.9, 1.0)
    brick.inputs["Mortar"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(comb_uv.outputs["Vector"], brick.inputs["Vector"])

    # Per-window cell random via Voronoi on brick grid
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 1.0
    vor.inputs["Randomness"].default_value = 0.0
    # Snap coordinates to integer bay cells
    snap_x = nt.nodes.new("ShaderNodeMath"); snap_x.operation = "FLOOR"
    nt.links.new(add_xy.outputs["Value"], snap_x.inputs[0])
    snap_z = nt.nodes.new("ShaderNodeMath"); snap_z.operation = "FLOOR"
    nt.links.new(sep.outputs["Z"], snap_z.inputs[0])
    snap_vec = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(snap_x.outputs["Value"], snap_vec.inputs["X"])
    nt.links.new(snap_z.outputs["Value"], snap_vec.inputs["Y"])
    snap_vec.inputs["Z"].default_value = seed_offset
    nt.links.new(snap_vec.outputs["Vector"], vor.inputs["Vector"])

    # Facade frame vs glass pane mask (Fac=1 on mortar/mullion, 0 on glass)
    is_glass = nt.nodes.new("ShaderNodeMapRange")
    is_glass.clamp = True
    is_glass.inputs["From Min"].default_value = 0.2
    is_glass.inputs["From Max"].default_value = 0.8
    is_glass.inputs["To Min"].default_value = 1.0
    is_glass.inputs["To Max"].default_value = 0.0
    nt.links.new(brick.outputs["Fac"], is_glass.inputs["Value"])

    # Lit office probability (~36% softly lit) + warm amber / cream / teal palette
    lit_ramp = nt.nodes.new("ShaderNodeValToRGB")
    lit_ramp.color_ramp.elements[0].position = 0.0
    lit_ramp.color_ramp.elements[0].color = (0.010, 0.024, 0.040, 1.0)
    e_dark = lit_ramp.color_ramp.elements.new(0.62)
    e_dark.color = (0.018, 0.038, 0.058, 1.0)
    e_warm1 = lit_ramp.color_ramp.elements.new(0.64)
    e_warm1.color = (0.95, 0.52, 0.16, 1.0)
    e_warm2 = lit_ramp.color_ramp.elements.new(0.64 + 0.26 * warm_ratio)
    e_warm2.color = (0.95, 0.70, 0.36, 1.0)
    lit_ramp.color_ramp.elements[-1].position = 0.94
    lit_ramp.color_ramp.elements[-1].color = (0.06, 0.30, 0.38, 1.0)
    nt.links.new(vor.outputs["Color"], lit_ramp.inputs["Fac"])

    # Emission mask: only inside glass panes (never on mullions!)
    em_strength_ramp = nt.nodes.new("ShaderNodeMapRange")
    em_strength_ramp.clamp = True
    em_strength_ramp.inputs["From Min"].default_value = 0.60
    em_strength_ramp.inputs["From Max"].default_value = 0.66
    em_strength_ramp.inputs["To Min"].default_value = 0.0
    em_strength_ramp.inputs["To Max"].default_value = 0.52
    # Use Voronoi Distance/Color R channel via SeparateColor
    sep_vor = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor.outputs["Color"], sep_vor.inputs["Color"])
    nt.links.new(sep_vor.outputs["Red"], em_strength_ramp.inputs["Value"])
    nt.links.new(sep_vor.outputs["Red"], lit_ramp.inputs["Fac"])

    em_masked = nt.nodes.new("ShaderNodeMath")
    em_masked.operation = "MULTIPLY"
    nt.links.new(em_strength_ramp.outputs["Result"], em_masked.inputs[0])
    nt.links.new(is_glass.outputs["Result"], em_masked.inputs[1])

    # Base color: dark gunmetal on mullions, deep tinted glass on panes
    base_mix = nt.nodes.new("ShaderNodeMix")
    base_mix.data_type = "RGBA"
    base_mix.inputs[6].default_value = (0.045, 0.055, 0.072, 1.0)
    base_mix.inputs[7].default_value = (0.025, 0.065, 0.090, 1.0)
    nt.links.new(is_glass.outputs["Result"], base_mix.inputs["Factor"])
    nt.links.new(base_mix.outputs[2], bsdf.inputs["Base Color"])

    # Roughness: 0.28 on mullions, 0.035 on glass
    r_mix = nt.nodes.new("ShaderNodeMapRange")
    r_mix.clamp = True
    r_mix.inputs["To Min"].default_value = 0.28
    r_mix.inputs["To Max"].default_value = 0.035
    nt.links.new(is_glass.outputs["Result"], r_mix.inputs["Value"])
    nt.links.new(r_mix.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic: 0.85 on mullions, 0.15 on reflective low-E glass
    m_mix = nt.nodes.new("ShaderNodeMapRange")
    m_mix.clamp = True
    m_mix.inputs["To Min"].default_value = 0.85
    m_mix.inputs["To Max"].default_value = 0.12
    nt.links.new(is_glass.outputs["Result"], m_mix.inputs["Value"])
    nt.links.new(m_mix.outputs["Result"], bsdf.inputs["Metallic"])

    em_col_in = get_bsdf_input(bsdf, ["Emission Color", "Emission"])
    if em_col_in:
        nt.links.new(lit_ramp.outputs["Color"], em_col_in)
    set_bsdf(bsdf, "Emission Strength", 1.0)
    em_str_in = get_bsdf_input(bsdf, "Emission Strength")
    if em_str_in:
        nt.links.new(em_masked.outputs["Value"], em_str_in)

    # Bump on mullions for crisp 3D depth
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.04
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_skyscrapers_and_skybridges():
    city_root = bpy.data.objects.new("UrbanCanyon_Root", None)
    bpy.context.collection.objects.link(city_root)

    rng = random.Random(20260101)
    cw_mats = [
        make_curtain_wall_glass_material(f"CurtainWall_{i}", seed_offset=float(i * 17.3), warm_ratio=0.78 if i % 2 == 0 else 0.62)
        for i in range(6)
    ]
    mat_mullion = make_pbr_mat("AnodizedMullion", (0.05, 0.062, 0.080), metallic=0.88, rough=0.26, coat=0.3)
    mat_lobby_glow = make_pbr_mat("LobbyWarmGlass", (0.42, 0.24, 0.09), metallic=0.15, rough=0.04, coat=1.0, em_col=(0.95, 0.52, 0.18), em_str=0.48)
    mat_skybridge_glow = make_pbr_mat("SkybridgeGlow", (0.65, 0.42, 0.16), metallic=0.05, rough=0.08, em_col=(1.0, 0.62, 0.24), em_str=0.88)
    mat_skybridge_glass = make_pbr_mat("SkybridgeGlass", (0.08, 0.20, 0.28), metallic=0.2, rough=0.04, coat=1.0)

    bm_towers = [bmesh.new() for _ in cw_mats]
    bm_mullion = bmesh.new()
    bm_lobby = bmesh.new()
    bm_br_glow = bmesh.new()
    bm_br_glass = bmesh.new()

    for row in range(22):
        y_pos = -82.0 + row * 12.0
        for side in (-1, 1):
            bw = 9.0 + rng.random() * 5.0
            bd = 9.2 + rng.random() * 2.2
            bh = 34.0 + rng.random() * 44.0
            bx = side * (13.6 + bw * 0.5)
            cw_idx = (row + (1 if side > 0 else 0)) % len(cw_mats)

            bm_add_box(bm_towers[cw_idx], (bx, y_pos, bh * 0.5), (bw, bd, bh))

            inner_x = side * 13.48
            for f in range(5):
                fy = y_pos - bd * 0.42 + f * (bd * 0.21)
                bm_add_box(bm_mullion, (inner_x, fy, bh * 0.5), (0.30, 0.16, bh))

            for fz in range(4, int(bh), 7):
                bm_add_box(bm_mullion, (inner_x, y_pos, float(fz)), (0.24, bd + 0.12, 0.26))

            bm_add_box(bm_lobby, (side * 13.78, y_pos, 2.2), (0.22, bd * 0.84, 3.8))
            bm_add_box(bm_mullion, (side * 12.75, y_pos, 4.35), (2.2, bd * 0.72, 0.16))

            if row % 3 == 0:
                bm_add_box(bm_mullion, (bx, y_pos, bh + 1.4), (bw * 0.42, bd * 0.42, 2.8))

    for idx_b, by in enumerate([36.0, 82.0]):
        bz = 15.2 + idx_b * 2.5
        bm_add_box(bm_mullion, (0.0, by, bz - 1.35), (27.6, 3.6, 0.35))
        bm_add_box(bm_mullion, (0.0, by, bz + 1.55), (27.6, 3.6, 0.32))
        bm_add_box(bm_br_glow, (0.0, by, bz + 0.10), (26.8, 2.4, 2.3))
        for rz in (-1.65, 1.65):
            bm_add_box(bm_br_glass, (0.0, by + rz, bz + 0.10), (27.0, 0.08, 2.6))
            for ix, x in enumerate(range(-12, 13, 3)):
                bm_add_box(bm_mullion, (float(x), by + rz, bz + 0.10), (0.16, 0.14, 2.7))
                bm_add_box(bm_mullion, (float(x) + 1.5, by + rz, bz + 0.10), (0.12, 0.12, 3.6), rot_euler=(0.0, math.radians(42.0 if ix % 2 == 0 else -42.0), 0.0))

    for idx, bm_t in enumerate(bm_towers):
        finalize_bmesh_obj(f"CurtainWallBatch_{idx}", bm_t, cw_mats[idx], city_root)
    finalize_bmesh_obj("CityMullionsBatch", bm_mullion, mat_mullion, city_root)
    finalize_bmesh_obj("CityLobbyGlowBatch", bm_lobby, mat_lobby_glow, city_root)
    finalize_bmesh_obj("SkybridgesGlowBatch", bm_br_glow, mat_skybridge_glow, city_root)
    finalize_bmesh_obj("SkybridgesGlassBatch", bm_br_glass, mat_skybridge_glass, city_root)

    return city_root


def build_streetlamps_and_atmosphere():
    lamp_root = bpy.data.objects.new("StreetLamps_Root", None)
    bpy.context.collection.objects.link(lamp_root)

    mat_pole = make_pbr_mat("LampPoleDarkSteel", (0.10, 0.12, 0.15), metallic=0.88, rough=0.28)
    mat_bulb = make_emissive_mat("LampBulb2800K", (1.0, 0.68, 0.28), strength=24.0)
    mat_sig_cyan = make_emissive_mat("TrafficSignalCyan", (0.12, 0.92, 0.72), strength=18.0)

    mat_mist = bpy.data.materials.new("AvenueMistVolume")
    mat_mist.use_nodes = True
    nt = mat_mist.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.48, 0.66, 0.78, 1.0)
    pv.inputs["Density"].default_value = 0.0032
    pv.inputs["Anisotropy"].default_value = 0.58
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 45.0, 18.0))
    mist_box = bpy.context.active_object
    mist_box.name = "AvenueRainMistVolume"
    mist_box.scale = (26.0, 260.0, 38.0)
    bpy.ops.object.transform_apply(scale=True)
    mist_box.parent = lamp_root
    mist_box.data.materials.append(mat_mist)

    bm_poles, bm_bulbs, bm_sigs = bmesh.new(), bmesh.new(), bmesh.new()

    for lz in range(-66, 156, 18):
        for side in (-1, 1):
            px = side * 9.8
            bm_add_cyl(bm_poles, (px, float(lz), 3.8), 0.09, 7.6, segs=12)
            bm_add_box(bm_poles, (side * 8.6, float(lz), 7.52), (2.4, 0.11, 0.11))
            hx = side * 7.5
            bm_add_box(bm_poles, (hx, float(lz), 7.46), (0.58, 0.28, 0.12))
            bm_add_sphere(bm_bulbs, (hx, float(lz), 7.36), 0.14, u_segs=12, v_segs=8)

            sp_data = bpy.data.lights.new(f"LampSpot_{side}_{lz}", type="SPOT")
            sp_data.energy = 3800.0
            sp_data.color = (1.0, 0.66, 0.28)
            sp_data.spot_size = math.radians(96.0)
            sp_data.spot_blend = 0.68
            sp_data.shadow_soft_size = 0.35
            sp_obj = bpy.data.objects.new(f"LampSpot_{side}_{lz}", sp_data)
            sp_obj.location = (hx, float(lz), 7.30)
            sp_obj.rotation_euler = (0.0, 0.0, 0.0)
            sp_obj.parent = lamp_root
            bpy.context.collection.objects.link(sp_obj)

        if lz in (-30, 6, 42, 78):
            for side in (-1, 1):
                bm_add_sphere(bm_sigs, (side * 9.5, float(lz) + 1.5, 4.4), 0.18, u_segs=10, v_segs=8)
                pt_data = bpy.data.lights.new(f"SigGlow_{side}_{lz}", type="POINT")
                pt_data.energy = 260.0
                pt_data.color = (0.12, 0.92, 0.72)
                pt_data.shadow_soft_size = 0.25
                pt_obj = bpy.data.objects.new(f"SigGlow_{side}_{lz}", pt_data)
                pt_obj.location = (side * 9.5, float(lz) + 1.5, 4.4)
                pt_obj.parent = lamp_root
                bpy.context.collection.objects.link(pt_obj)

    finalize_bmesh_obj("LampPolesBatch", bm_poles, mat_pole, lamp_root, smooth=True, split_deg=35)
    finalize_bmesh_obj("LampBulbsBatch", bm_bulbs, mat_bulb, lamp_root, smooth=True)
    finalize_bmesh_obj("TrafficSignalsBatch", bm_sigs, mat_sig_cyan, lamp_root, smooth=True)

    # Key directional moonlight / twilight canyon fill so building facades & car roof read crisply
    sun_d = bpy.data.lights.new("TwilightRimSun", type="SUN")
    sun_d.energy = 0.75
    sun_d.color = (0.42, 0.76, 0.96)
    sun_d.angle = math.radians(8.0)
    sun_o = bpy.data.objects.new("TwilightRimSun", sun_d)
    sun_o.rotation_euler = Vector((0.35, 0.45, -0.82)).normalized().to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(sun_o)

    return lamp_root


# ---------------------------------------------------------------------------
# 8. Hero Sports Coupe (CarConcept.glb + Subsurf Fallback) & Taillight Laser Trails
# ---------------------------------------------------------------------------
def upgrade_car_materials_cycles(car_meshes):
    mat_crimson = make_pbr_mat("CoupeCrimsonClearcoat", (0.48, 0.032, 0.062), metallic=0.88, rough=0.14, coat=1.0, coat_rough=0.025)
    mat_silver = make_pbr_mat("CoupeSilverTrim", (0.72, 0.76, 0.82), metallic=0.92, rough=0.16, coat=0.85, coat_rough=0.04)
    mat_glass = bpy.data.materials.new("CoupeSmokedGlass")
    mat_glass.use_nodes = True
    bsdf_g = mat_glass.node_tree.nodes.get("Principled BSDF")
    set_bsdf(bsdf_g, "Base Color", (0.04, 0.08, 0.12, 1.0))
    set_bsdf(bsdf_g, "Roughness", 0.04)
    set_bsdf(bsdf_g, "IOR", 1.50)
    set_bsdf(bsdf_g, "Transmission Weight", 0.62)
    set_bsdf(bsdf_g, "Coat Weight", 1.0)

    mat_head = make_emissive_mat("CoupeLEDHeadlight", (0.86, 0.96, 1.0), strength=22.0)
    mat_tail = make_emissive_mat("CoupeCrimsonTaillight", (1.0, 0.06, 0.10), strength=24.0)
    mat_signal = make_emissive_mat("CoupeAmberSignal", (1.0, 0.56, 0.12), strength=8.0)
    mat_tire = make_pbr_mat("CoupeWetTire", (0.028, 0.030, 0.035), metallic=0.0, rough=0.68)
    mat_rim = make_pbr_mat("CoupeAlloyRim", (0.84, 0.87, 0.92), metallic=0.96, rough=0.14, coat=0.45)
    mat_interior = make_pbr_mat("CoupeInteriorDark", (0.08, 0.10, 0.13), metallic=0.1, rough=0.45)

    for obj in car_meshes:
        if obj.type != "MESH" or not obj.data:
            continue
        for idx, m in enumerate(obj.data.materials):
            if not m:
                continue
            n = m.name
            if "Paint 1" in n:
                obj.data.materials[idx] = mat_crimson
            elif "Paint 2" in n:
                obj.data.materials[idx] = mat_silver
            elif "Glass" in n:
                obj.data.materials[idx] = mat_glass
            elif "Headlight" in n:
                obj.data.materials[idx] = mat_head
            elif "Brakelight" in n:
                obj.data.materials[idx] = mat_tail
            elif "Signallight" in n:
                obj.data.materials[idx] = mat_signal
            elif "Tire" in n:
                obj.data.materials[idx] = mat_tire
            elif "Rim" in n or "Disc" in n:
                obj.data.materials[idx] = mat_rim
            elif "Interior" in n:
                obj.data.materials[idx] = mat_interior


def build_subsurf_coupe_fallback(car_root):
    """Fallback sleek subdivided crimson/silver GT coupe if CarConcept.glb is unavailable."""
    mat_crimson = make_pbr_mat("FallbackCrimson", (0.48, 0.032, 0.062), metallic=0.88, rough=0.14, coat=1.0, coat_rough=0.025)
    mat_silver = make_pbr_mat("FallbackSilver", (0.72, 0.76, 0.82), metallic=0.92, rough=0.16, coat=0.85)
    mat_glass = make_pbr_mat("FallbackGlass", (0.03, 0.07, 0.11), metallic=0.25, rough=0.04, coat=1.0)
    mat_tire = make_pbr_mat("FallbackTire", (0.028, 0.030, 0.035), metallic=0.0, rough=0.72)
    mat_head = make_emissive_mat("FallbackHead", (0.86, 0.96, 1.0), strength=22.0)
    mat_tail = make_emissive_mat("FallbackTail", (1.0, 0.06, 0.10), strength=24.0)

    # Body loft along -Y forward
    mesh_b = bpy.data.meshes.new("CoupeSubsurfBody")
    bm = bmesh.new()
    sections = [
        ( 2.65, 1.12, 0.98, 0.30, 0.86),  # rear (+Y)
        ( 1.40, 1.38, 1.24, 0.18, 0.98),
        (-0.20, 1.32, 1.18, 0.18, 0.92),
        (-1.45, 1.36, 1.22, 0.18, 0.88),
        (-2.65, 0.96, 0.82, 0.24, 0.56),  # front (-Y)
    ]
    rings = []
    for y, wb, wt, zb, zt in sections:
        v0 = bm.verts.new((-wb, y, zb))
        v1 = bm.verts.new(( wb, y, zb))
        v2 = bm.verts.new(( wt, y, zt))
        v3 = bm.verts.new((-wt, y, zt))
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

    body = bpy.data.objects.new("CoupeSubsurfBody", mesh_b)
    bpy.context.collection.objects.link(body)
    sub = body.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 3
    sub.render_levels = 3
    body.parent = car_root
    body.data.materials.append(mat_crimson)
    smooth_shade(body)

    # Glass canopy
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.25, 1.05))
    canopy = bpy.context.active_object
    canopy.scale = (1.42, 2.35, 0.55)
    sub_c = canopy.modifiers.new("Subsurf", "SUBSURF")
    sub_c.levels = 3
    sub_c.render_levels = 3
    canopy.parent = car_root
    canopy.data.materials.append(mat_glass)
    smooth_shade(canopy)

    # 4 Wheels with silver rims
    wheel_objs = []
    for wx, wy in [(-0.92, -1.62), (0.92, -1.62), (-0.94, 1.56), (0.94, 1.56)]:
        w_grp = bpy.data.objects.new(f"FallbackWheel_{wx}_{wy}", None)
        bpy.context.collection.objects.link(w_grp)
        w_grp.parent = car_root
        w_grp.location = (wx, wy, 0.36)
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.36, depth=0.28, location=(0, 0, 0), rotation=(0, math.pi * 0.5, 0))
        tire = bpy.context.active_object
        tire.parent = w_grp
        tire.data.materials.append(mat_tire)
        smooth_shade(tire, split_deg=35)
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.23, depth=0.29, location=(0, 0, 0), rotation=(0, math.pi * 0.5, 0))
        rim = bpy.context.active_object
        rim.parent = w_grp
        rim.data.materials.append(mat_silver)
        smooth_shade(rim, split_deg=30)
        wheel_objs.append(w_grp)

    # Headlights (-Y) & Taillights (+Y)
    for sx in (-0.68, 0.68):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -2.52, 0.54))
        hl = bpy.context.active_object
        hl.scale = (0.34, 0.12, 0.08)
        hl.parent = car_root
        hl.data.materials.append(mat_head)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 2.55, 0.72))
    tl = bpy.context.active_object
    tl.scale = (1.65, 0.08, 0.08)
    tl.parent = car_root
    tl.data.materials.append(mat_tail)

    return wheel_objs, 0.36


def add_volumetric_headlight_and_taillight_trails(car_root):
    # Real Cycles Headlight Spots pointing along -Y_b (aligned to BodyHeadlights)
    for sx in (-0.90, 0.90):
        sp_data = bpy.data.lights.new(f"CarHeadSpot_{sx}", type="SPOT")
        sp_data.energy = 5200.0
        sp_data.color = (0.82, 0.95, 1.0)
        sp_data.spot_size = math.radians(46.0)
        sp_data.spot_blend = 0.55
        sp_data.shadow_soft_size = 0.08
        sp = bpy.data.objects.new(f"CarHeadSpot_{sx}", sp_data)
        sp.location = (sx, -2.62, 0.84)
        sp.rotation_euler = Vector((0.0, -1.0, -0.11)).normalized().to_track_quat("-Z", "Y").to_euler()
        sp.parent = car_root
        bpy.context.collection.objects.link(sp)

        # Ultra-subtle headlight beam cone (no muddy haze blob in front of bumper)
        mat_cone = bpy.data.materials.new(f"HeadConeVol_{sx}")
        mat_cone.use_nodes = True
        nt = mat_cone.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        pv = nt.nodes.new("ShaderNodeVolumePrincipled")
        pv.inputs["Color"].default_value = (0.72, 0.94, 1.0, 1.0)
        pv.inputs["Density"].default_value = 0.0022
        pv.inputs["Anisotropy"].default_value = 0.82
        pv.inputs["Emission Color"].default_value = (0.62, 0.90, 1.0, 1.0)
        pv.inputs["Emission Strength"].default_value = 0.0
        nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])

        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.68, radius2=0.10, depth=6.4, location=(sx, -5.85, 0.76), rotation=(math.pi * 0.5, 0.0, 0.0))
        cone = bpy.context.active_object
        cone.name = f"CarHeadCone_{sx}"
        cone.parent = car_root
        cone.visible_shadow = False
        cone.data.materials.append(mat_cone)

    # Glowing Crimson Laser Taillight Trails extending behind (+Y_b)
    mat_trail = bpy.data.materials.new("CrimsonTaillightTrail")
    mat_trail.use_nodes = True
    nt = mat_trail.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    tr_sh = nt.nodes.new("ShaderNodeBsdfTransparent")
    em_sh = nt.nodes.new("ShaderNodeEmission")
    em_sh.inputs["Color"].default_value = (1.0, 0.08, 0.14, 1.0)
    em_sh.inputs["Strength"].default_value = 14.0
    nt.links.new(tr_sh.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em_sh.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    # Fade from u=0 (near taillight) to u=1 (4.8m behind)
    fade_u = nt.nodes.new("ShaderNodeMapRange")
    fade_u.interpolation_type = "SMOOTHSTEP"
    fade_u.clamp = True
    fade_u.inputs["From Min"].default_value = 0.0
    fade_u.inputs["From Max"].default_value = 1.0
    fade_u.inputs["To Min"].default_value = 0.72
    fade_u.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["X"], fade_u.inputs["Value"])

    # Soft edge across ribbon width V
    edge_v = nt.nodes.new("ShaderNodeMath"); edge_v.operation = "SUBTRACT"
    edge_v.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], edge_v.inputs[0])
    abs_v = nt.nodes.new("ShaderNodeMath"); abs_v.operation = "ABSOLUTE"
    nt.links.new(edge_v.outputs["Value"], abs_v.inputs[0])
    fade_v = nt.nodes.new("ShaderNodeMapRange")
    fade_v.interpolation_type = "SMOOTHSTEP"
    fade_v.clamp = True
    fade_v.inputs["From Min"].default_value = 0.0
    fade_v.inputs["From Max"].default_value = 0.48
    fade_v.inputs["To Min"].default_value = 1.0
    fade_v.inputs["To Max"].default_value = 0.0
    nt.links.new(abs_v.outputs["Value"], fade_v.inputs["Value"])

    fac_mul = nt.nodes.new("ShaderNodeMath"); fac_mul.operation = "MULTIPLY"
    nt.links.new(fade_u.outputs["Result"], fac_mul.inputs[0])
    nt.links.new(fade_v.outputs["Result"], fac_mul.inputs[1])
    nt.links.new(fac_mul.outputs["Value"], mix_sh.inputs["Fac"])

    for sx in (-0.81, 0.81):
        mesh_t = bpy.data.meshes.new(f"TailTrailMesh_{sx}")
        bm = bmesh.new()
        n_seg = 16
        trail_len = 4.6
        segs = []
        for i in range(n_seg + 1):
            u = i / float(n_seg)
            y = 2.40 + u * trail_len
            half_h = 0.032 * (1.0 - 0.55 * u)
            z_c = 1.245 + 0.02 * math.sin(u * math.pi)
            v0 = bm.verts.new((sx, y, z_c - half_h))
            v1 = bm.verts.new((sx, y, z_c + half_h))
            segs.append((v0, v1, u))
        uv_layer = bm.loops.layers.uv.new("UVMap")
        for i in range(n_seg):
            v00, v01, u0 = segs[i]
            v10, v11, u1 = segs[i + 1]
            f = bm.faces.new((v00, v10, v11, v01))
            f.loops[0][uv_layer].uv = (u0, 0.0)
            f.loops[1][uv_layer].uv = (u1, 0.0)
            f.loops[2][uv_layer].uv = (u1, 1.0)
            f.loops[3][uv_layer].uv = (u0, 1.0)
        bm.to_mesh(mesh_t)
        bm.free()

        t_obj = bpy.data.objects.new(f"TailTrail_{sx}", mesh_t)
        bpy.context.collection.objects.link(t_obj)
        t_obj.parent = car_root
        t_obj.visible_shadow = False
        t_obj.data.materials.append(mat_trail)

    # Rear crimson point glow onto wet asphalt
    pt_rear = bpy.data.lights.new("CarRearRedGlow", type="POINT")
    pt_rear.energy = 180.0
    pt_rear.color = (1.0, 0.08, 0.14)
    pt_rear.shadow_soft_size = 0.3
    pt_r_obj = bpy.data.objects.new("CarRearRedGlow", pt_rear)
    pt_r_obj.location = (0.0, 2.85, 0.68)
    pt_r_obj.parent = car_root
    bpy.context.collection.objects.link(pt_r_obj)


def build_hero_coupe(assets_dir):
    car_root = bpy.data.objects.new("HeroSportsCoupe", None)
    bpy.context.collection.objects.link(car_root)

    glb_path = find_car_glb(assets_dir)
    wheel_nodes = []
    wheel_radius = 0.34

    if glb_path:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        imported = [o for o in bpy.data.objects if o not in before]

        # Hide license plate & steering emblem
        for o in imported:
            if any(k in o.name for k in ("License Plate", "InteriorSteeringEmblem")):
                o.hide_render = True
                o.hide_viewport = True

        # Find top-level imported objects and parent to a normalized sub-root
        sub_root = bpy.data.objects.new("CarConcept_Norm", None)
        bpy.context.collection.objects.link(sub_root)
        sub_root.parent = car_root
        for o in imported:
            if o.parent is None:
                o.parent = sub_root

        bpy.context.view_layer.update()

        # Check headlight vs brakelight Y coordinate so car faces -Y_b (Three.js +Z)
        head_ys, brake_ys = [], []
        for o in imported:
            if o.type != "MESH" or o.hide_render:
                continue
            mat_names = " ".join((m.name for m in o.data.materials if m))
            mw = o.matrix_world
            center_y = (mw @ Vector((0, 0, 0))).y
            if "Headlight" in mat_names:
                head_ys.append(center_y)
            if "Brakelight" in mat_names:
                brake_ys.append(center_y)

        if head_ys and brake_ys and (sum(head_ys) / len(head_ys)) > (sum(brake_ys) / len(brake_ys)):
            sub_root.rotation_euler = (0.0, 0.0, math.pi)
            bpy.context.view_layer.update()

        # Straighten wheel pivots & switch rotation_mode from QUATERNION -> XYZ so spin keyframes take effect!
        wheel_exact = {"WheelFrontL", "WheelFrontR", "WheelRearL", "WheelRearR"}
        for o in imported:
            if o.name in wheel_exact:
                e_init = o.rotation_quaternion.to_euler("XYZ") if o.rotation_mode == "QUATERNION" else o.rotation_euler.copy()
                o.rotation_mode = "XYZ"
                o.rotation_euler = (e_init.x, 0.0, 0.0)
        bpy.context.view_layer.update()

        # Keep brake calipers stationary relative to chassis while wheels/rims/discs spin
        for o in imported:
            if o.name in wheel_exact:
                for child in list(o.children):
                    if "BrakePad" in child.name and o.parent is not None:
                        mw_c = child.matrix_world.copy()
                        child.parent = o.parent
                        child.matrix_world = mw_c

        # Compute exact vertex-level bounding box (NOT bound_box corners) so tires rest flush at z=0.000
        xs, ys, zs = [], [], []
        for o in imported:
            if o.type != "MESH" or o.hide_render:
                continue
            mw = o.matrix_world
            for v in o.data.vertices:
                wc = mw @ v.co
                xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)

        if xs and ys and zs:
            len_y = max(ys) - min(ys)
            scale_f = 5.65 / max(0.1, len_y)
            sub_root.scale = (scale_f, scale_f, scale_f)
            bpy.context.view_layer.update()

            xs2, ys2, zs2 = [], [], []
            for o in imported:
                if o.type != "MESH" or o.hide_render:
                    continue
                mw = o.matrix_world
                for v in o.data.vertices:
                    wc = mw @ v.co
                    xs2.append(wc.x); ys2.append(wc.y); zs2.append(wc.z)
            cx = 0.5 * (min(xs2) + max(xs2))
            cy = 0.5 * (min(ys2) + max(ys2))
            min_z = min(zs2)
            sub_root.location = (-cx, -cy, -min_z)
            bpy.context.view_layer.update()

        upgrade_car_materials_cycles(imported)

        # Collect exact 4 wheel pivot empties and measure true tire outer radius from vertices
        tire_zs = []
        for o in imported:
            nm = o.name
            if nm in wheel_exact:
                wheel_nodes.append((o, o.rotation_euler.copy()))
            if o.type == "MESH" and not o.hide_render and any("Tire" in (m.name if m else "") for m in o.data.materials):
                mw = o.matrix_world
                vzs = [(mw @ v.co).z for v in o.data.vertices]
                if vzs:
                    tire_zs.append(0.5 * (max(vzs) - min(vzs)))
        if tire_zs:
            wheel_radius = max(0.20, sum(tire_zs) / len(tire_zs))

        if not wheel_nodes:
            for o in imported:
                if "Wheel" in o.name and o.parent == sub_root:
                    wheel_nodes.append((o, o.rotation_euler.copy()))

        print(f"[build_street_cycles] Loaded CarConcept.glb ({len(imported)} objs, {len(wheel_nodes)} wheels, r={wheel_radius:.3f}m)")
    else:
        wheel_objs, wheel_radius = build_subsurf_coupe_fallback(car_root)
        wheel_nodes = [(w, w.rotation_euler.copy()) for w in wheel_objs]
        print("[build_street_cycles] Used Subsurf GT coupe fallback")

    add_volumetric_headlight_and_taillight_trails(car_root)
    return car_root, wheel_nodes, wheel_radius


# ---------------------------------------------------------------------------
# 9. Motion-Blurred 3D Falling Rain Streaks
# ---------------------------------------------------------------------------
def build_3d_rain_streaks():
    mat_rain = bpy.data.materials.new("RainStreakGlass")
    mat_rain.use_nodes = True
    nt = mat_rain.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    tr_sh = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl_sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(gl_sh, "Base Color", (0.72, 0.90, 1.0, 1.0))
    set_bsdf(gl_sh, "Roughness", 0.05)
    set_bsdf(gl_sh, "Transmission Weight", 0.92)
    set_bsdf(gl_sh, ["Emission Color", "Emission"], (0.45, 0.72, 0.88, 1.0))
    set_bsdf(gl_sh, "Emission Strength", 0.65)
    mix_sh.inputs["Fac"].default_value = 0.28
    nt.links.new(tr_sh.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(gl_sh.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Two alternating falling rain sheets (staggered loop for seamless 24m/s vertical motion blur!)
    rng = random.Random(7731)
    sheets = []
    for s_idx in range(2):
        bm = bmesh.new()
        for _ in range(420):
            rx = (rng.random() - 0.5) * 24.0
            ry = -55.0 + rng.random() * 145.0
            rz = 0.5 + rng.random() * 24.0
            # Slight wind slant
            dx = -0.025
            dz = -0.22
            w = 0.008
            v0 = bm.verts.new((rx - w, ry, rz))
            v1 = bm.verts.new((rx + w, ry, rz))
            v2 = bm.verts.new((rx + dx + w, ry, rz + dz))
            v3 = bm.verts.new((rx + dx - w, ry, rz + dz))
            bm.faces.new((v0, v1, v2, v3))
        mesh = bpy.data.meshes.new(f"RainSheetMesh_{s_idx}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"RainSheet_{s_idx}", mesh)
        bpy.context.collection.objects.link(obj)
        obj.visible_shadow = False
        obj.data.materials.append(mat_rain)
        sheets.append(obj)

    # Linear vertical motion across every 24 frames (wraps cleanly; motion blur creates crisp streaks!)
    cycle = 24
    for f in range(1, TOTAL_FRAMES + 1):
        for s_idx, obj in enumerate(sheets):
            u = ((f - 1 + s_idx * 12) % cycle) / float(cycle)
            obj.location = (0.0, 0.0, 12.0 - u * 24.0)
            obj.keyframe_insert("location", frame=f)
    for obj in sheets:
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    return sheets


# ---------------------------------------------------------------------------
# 10. Scene Assembly, Keyframe Baking & Rendering
# ---------------------------------------------------------------------------
def build_and_render(args):
    assets_dir = os.path.abspath(args.assets_dir) if args.assets_dir else resolve_default_assets_dir()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_gpu(scene, args)
    setup_compositor(scene)
    setup_rainy_twilight_world(scene, assets_dir)

    build_avenue_roadway(assets_dir)
    build_skyscrapers_and_skybridges()
    build_streetlamps_and_atmosphere()
    car_root, wheel_nodes, wheel_radius = build_hero_coupe(assets_dir)
    build_3d_rain_streaks()

    # Camera matching Three.js vertical FOV contract exactly
    cam_data = bpy.data.cameras.new("Act01StreetCam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_data.clip_start = 0.15
    cam_data.clip_end = 600.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 5.6
    cam_obj = bpy.data.objects.new("Act01StreetCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Bake every frame 1..480 so 3-stage trajectory + car velocity + wheel spin have 0 spline overshoot
    prev_cam_eul = None
    for fnum in range(1, TOTAL_FRAMES + 1):
        t = (fnum - 1) / float(FPS)
        car_y = -eval_car_z_three(t)
        car_root.location = (0.0, car_y, 0.0)
        car_root.keyframe_insert("location", frame=fnum)

        spin = (t * 6.95) / max(0.18, wheel_radius)
        for w_obj, base_eul in wheel_nodes:
            w_obj.rotation_euler = (base_eul.x + spin, base_eul.y, base_eul.z)
            w_obj.keyframe_insert("rotation_euler", frame=fnum)

        cam_pos, cam_tgt, fov_deg = eval_camera_contract(t)
        cam_obj.location = cam_pos
        cam_obj.keyframe_insert("location", frame=fnum)

        rot_quat = (cam_tgt - cam_pos).normalized().to_track_quat("-Z", "Y")
        eul = rot_quat.to_euler("XYZ", prev_cam_eul) if prev_cam_eul is not None else rot_quat.to_euler("XYZ")
        prev_cam_eul = eul.copy()
        cam_obj.rotation_euler = eul
        cam_obj.keyframe_insert("rotation_euler", frame=fnum)

        cam_data.lens = 12.0 / math.tan(math.radians(fov_deg) * 0.5)
        cam_data.keyframe_insert("lens", frame=fnum)

        dist_car = (Vector((0.0, car_y, 0.7)) - cam_pos).length
        cam_data.dof.focus_distance = clamp(dist_car, 4.5, 42.0) if t < 13.5 else 38.0
        cam_data.dof.keyframe_insert("focus_distance", frame=fnum)

    # Set linear interpolation across dense per-frame samples for exact velocity blur
    for obj in [car_root, cam_obj] + [w[0] for w in wheel_nodes]:
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"

    if args.frames:
        frame_list = [int(x.strip()) for x in args.frames.split(",") if x.strip()]
        frame_list = [f for f in frame_list if 1 <= f <= TOTAL_FRAMES]
    elif args.preview:
        frame_list = list(PREVIEW_FRAMES)
    else:
        frame_list = list(range(max(1, args.start), min(TOTAL_FRAMES, args.end) + 1))

    print(f"[build_street_cycles] Rendering {len(frame_list)} frame(s) -> {out_dir}")
    for i, fnum in enumerate(frame_list, 1):
        scene.frame_set(fnum)
        out_path = os.path.join(out_dir, f"f{fnum:04d}.jpg")
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        if i == 1 or i % 20 == 0 or i == len(frame_list):
            print(f"[build_street_cycles] Progress {i}/{len(frame_list)}: {out_path}", flush=True)

    print("[build_street_cycles] ALL DONE.")


if __name__ == "__main__":
    build_and_render(parse_args())
