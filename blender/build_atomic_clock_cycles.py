#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Act 3 (44-68s, 720 frames @ 30fps -> 60fps via RIFE v4.25):
Rubidium Laser Atomic Clock Optical Cavity -> Viewport Pullback -> Beidou-3 & 8K Earth
Blender 4.2 LTS Cycles CUDA/OptiX Generator.

3-Stage Unbroken Single-Take Choreography (matching scene03_relativity.js HUD safe zones):
  - 0-10s  (frames 1-300):   Extreme cinema macro inside the Rubidium Laser Optical Cavity:
                             sapphire vacuum sphere (IOR 1.77), wound copper Helmholtz coils,
                             machined titanium/anodized housing with chamfered bolts, volumetric
                             cyan-gold laser standing-wave beams trapping pulsing quantum cloud.
  - 10-16s (frames 301-480): Smooth unbroken Bezier pullback through the circular titanium
                             payload-bay viewport flange framed by crinkle gold MLI foil.
  - 16-24s (frames 481-720): Full Beidou-3 satellite (gold MLI, cobalt solar arrays, helical
                             L-band antenna) gliding above 8K Earth's sunlit blue atmospheric
                             limb & subtle luminous golden spacetime geodesic light filaments.

CLI:
  blender -b -P build_atomic_clock_cycles.py -- --out <dir> --assets-dir <dir> --samples 96 [--preview] [--frames 90,270,450,630] [--start 1] [--end 720] [--engine CYCLES]
"""

import argparse
import glob
import math
import os
import sys
import bpy
import bmesh
from mathutils import Euler, Vector

FPS = 30
TOTAL_FRAMES = 720
DURATION_SEC = 24.0
PREVIEW_FRAMES = [90, 270, 450, 630]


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
    default_out = os.path.join(root, "01-输入素材库(Inputs)", "blender_renders", "act03_relativity_cycles")
    parser = argparse.ArgumentParser(description="Act 3 Atomic Clock Cavity & Beidou-3 (Blender 4.2 Cycles GPU)")
    parser.add_argument("--out", default=default_out, help="Output frame directory")
    parser.add_argument("--assets-dir", default="", help="Path to 01-输入素材库(Inputs)/assets")
    parser.add_argument("--samples", type=int, default=48, help="Cycles samples per frame")
    parser.add_argument("--preview", action="store_true", help="Render 4 hero preview frames (90,270,450,630)")
    parser.add_argument("--frames", default="", help="Comma-separated frame override")
    parser.add_argument("--start", type=int, default=1, help="Start frame (1-720)")
    parser.add_argument("--end", type=int, default=TOTAL_FRAMES, help="End frame (1-720)")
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
# 1. Math & Interpolation Helpers
# ---------------------------------------------------------------------------
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0 if abs(e1 - e0) > 1e-8 else 1.0))
    return t * t * (3.0 - 2.0 * t)


def ease_in_out_cubic(t):
    u = clamp(t)
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) * 0.5


def catmull_rom_vec(pts, t_norm):
    """Smooth C1 spline across control points pts for t_norm in [0, 1]."""
    n = len(pts) - 1
    if n <= 0:
        return pts[0].copy()
    u = clamp(t_norm) * n
    i = min(n - 1, int(math.floor(u)))
    f = u - i
    p0 = pts[max(0, i - 1)]
    p1 = pts[i]
    p2 = pts[min(n, i + 1)]
    p3 = pts[min(n, i + 2)]
    f2 = f * f
    f3 = f2 * f
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * f
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * f3
    )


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
    scene.render.motion_blur_shutter = 0.5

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
        cy.sample_clamp_direct = 12.0
        cy.sample_clamp_indirect = 4.0
        print(f"[build_atomic_clock_cycles] Cycles backend={chosen_backend} devices={enabled_devs} samples={args.samples}")

    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.05
    scene.view_settings.gamma = 1.0


def setup_compositor(scene):
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 1.10
    glare.mix = -0.65
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (1.052, 1.064, 1.084)
    cb.gamma = (1.04, 1.05, 1.06)
    cb.gain = (1.00, 1.00, 0.99)

    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.width = 0.90
    mask.height = 0.88
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.use_relative = True
    blur.factor_x = 26.0
    blur.factor_y = 26.0
    nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])

    vig_map = nt.nodes.new("CompositorNodeMapRange")
    vig_map.use_clamp = True
    vig_map.inputs["From Min"].default_value = 0.0
    vig_map.inputs["From Max"].default_value = 1.0
    vig_map.inputs["To Min"].default_value = 0.92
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
# 3. Material Builders (Metal Plates, Sapphire IOR 1.77, Gold MLI, Solar, Copper)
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


def make_pbr_metal(name, color, rough=0.25, metal=0.92, coat=0.2, aniso=0.25):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_bsdf(bsdf, "Base Color", (*color[:3], 1.0))
    set_bsdf(bsdf, "Metallic", metal)
    set_bsdf(bsdf, "Roughness", rough)
    set_bsdf(bsdf, "Coat Weight", coat)
    set_bsdf(bsdf, ["Anisotropic", "Anisotropic IOR Level"], aniso)
    return mat


def make_textured_metal_plate_material(name, assets_dir, tint=(0.76, 0.64, 0.44), scale=1.6, rough_bias=0.24):
    """Brushed/machined aerospace metal using Poly Haven pbr_metal_plate_02 / pbr_metal_plate."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.94)
    set_bsdf(bsdf, "Coat Weight", 0.18)
    set_bsdf(bsdf, ["Anisotropic", "Anisotropic IOR Level"], 0.35)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    diff_p = find_asset(assets_dir, "pbr_metal_plate_02_diff_*.jpg", "pbr_metal_plate_diff_*.jpg")
    nor_p = find_asset(assets_dir, "pbr_metal_plate_02_nor_*.jpg", "pbr_metal_plate_nor_*.jpg")
    rough_p = find_asset(assets_dir, "pbr_metal_plate_02_rough_*.jpg", "pbr_metal_plate_rough_*.jpg")

    if diff_p:
        idiff = nt.nodes.new("ShaderNodeTexImage")
        idiff.image = load_img(diff_p, "sRGB")
        idiff.projection = "BOX"
        idiff.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], idiff.inputs["Vector"])
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.blend_type = "MULTIPLY"
        mix_c.inputs["Factor"].default_value = 0.85
        mix_c.inputs[7].default_value = (*tint[:3], 1.0)
        nt.links.new(idiff.outputs["Color"], mix_c.inputs[6])
        nt.links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
    else:
        set_bsdf(bsdf, "Base Color", (*tint[:3], 1.0))

    if rough_p:
        irgh = nt.nodes.new("ShaderNodeTexImage")
        irgh.image = load_img(rough_p, "Non-Color")
        irgh.projection = "BOX"
        irgh.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], irgh.inputs["Vector"])
        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.clamp = True
        rmap.inputs["To Min"].default_value = max(0.08, rough_bias - 0.10)
        rmap.inputs["To Max"].default_value = min(0.65, rough_bias + 0.16)
        nt.links.new(irgh.outputs["Color"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        set_bsdf(bsdf, "Roughness", rough_bias)

    if nor_p:
        inor = nt.nodes.new("ShaderNodeTexImage")
        inor.image = load_img(nor_p, "Non-Color")
        inor.projection = "BOX"
        inor.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], inor.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.38
        nt.links.new(inor.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_gold_mli_material():
    mat = bpy.data.materials.new("BDS3_CrinkleGoldMLI")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Base Color", (0.88, 0.58, 0.15, 1.0))
    set_bsdf(bsdf, "Metallic", 0.99)
    set_bsdf(bsdf, "Coat Weight", 0.22)
    set_bsdf(bsdf, "Coat Roughness", 0.14)
    set_bsdf(bsdf, ["Anisotropic", "Anisotropic IOR Level"], 0.24)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 9.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.72
    noise.inputs["Distortion"].default_value = 1.15
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    add_h = nt.nodes.new("ShaderNodeMath")
    add_h.operation = "ADD"
    nt.links.new(vor.outputs["Distance"], add_h.inputs[0])
    nt.links.new(noise.outputs["Fac"], add_h.inputs[1])

    bump1 = nt.nodes.new("ShaderNodeBump")
    bump1.inputs["Strength"].default_value = 0.78
    bump1.inputs["Distance"].default_value = 0.035
    nt.links.new(add_h.outputs["Value"], bump1.inputs["Height"])

    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 85.0
    fine.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])

    bump2 = nt.nodes.new("ShaderNodeBump")
    bump2.inputs["Strength"].default_value = 0.22
    bump2.inputs["Distance"].default_value = 0.004
    nt.links.new(fine.outputs["Fac"], bump2.inputs["Height"])
    nt.links.new(bump1.outputs["Normal"], bump2.inputs["Normal"])
    nt.links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = 0.14
    rmap.inputs["To Max"].default_value = 0.30
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def make_solar_panel_material():
    mat = bpy.data.materials.new("BDS3_CobaltSolar")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.58)
    set_bsdf(bsdf, "Coat Weight", 0.90)
    set_bsdf(bsdf, "Coat Roughness", 0.05)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 14.0
    brick.inputs["Mortar Size"].default_value = 0.02
    brick.inputs["Mortar Smooth"].default_value = 0.02
    brick.inputs["Color1"].default_value = (0.015, 0.068, 0.28, 1.0)
    brick.inputs["Color2"].default_value = (0.028, 0.125, 0.44, 1.0)
    brick.inputs["Mortar"].default_value = (0.52, 0.64, 0.78, 1.0)
    brick.inputs["Brick Width"].default_value = 0.45
    brick.inputs["Row Height"].default_value = 0.22
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    set_bsdf(bsdf, "Roughness", 0.18)
    return mat


def make_sapphire_glass_material():
    """True Cycles refractive sapphire glass (IOR 1.77) with subtle icy-blue rim dispersion."""
    mat = bpy.data.materials.new("SapphireVacuumGlass")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Base Color", (0.76, 0.91, 1.0, 1.0))
    set_bsdf(bsdf, "Metallic", 0.0)
    set_bsdf(bsdf, "Roughness", 0.014)
    set_bsdf(bsdf, "IOR", 1.77)
    set_bsdf(bsdf, "Transmission Weight", 0.98)
    set_bsdf(bsdf, "Coat Weight", 0.65)
    set_bsdf(bsdf, "Coat Roughness", 0.012)

    # Subtle sapphire Fresnel edge sheen so sphere contour glows cleanly
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.24
    em_mix = nt.nodes.new("ShaderNodeMix")
    em_mix.data_type = "RGBA"
    em_mix.inputs[6].default_value = (0.04, 0.18, 0.42, 1.0)
    em_mix.inputs[7].default_value = (0.28, 0.68, 1.0, 1.0)
    nt.links.new(lw.outputs["Facing"], em_mix.inputs["Factor"])
    em_in = get_bsdf_input(bsdf, ["Emission Color", "Emission"])
    if em_in:
        nt.links.new(em_mix.outputs[2], em_in)
    em_s = nt.nodes.new("ShaderNodeMath")
    em_s.operation = "MULTIPLY"
    em_s.inputs[1].default_value = 0.85
    nt.links.new(lw.outputs["Fresnel"], em_s.inputs[0])
    em_s_in = get_bsdf_input(bsdf, "Emission Strength")
    if em_s_in:
        nt.links.new(em_s.outputs["Value"], em_s_in)

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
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
# 4. World Space & 8K NASA Earth + Feathered Rayleigh Atmosphere
# ---------------------------------------------------------------------------
def setup_cosmic_space_world(scene, brightness=1.15):
    world = bpy.data.worlds.new("RelativitySpaceWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = brightness
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Clean deep orbital navy gradient (keeps left/right telemetry cards 100% legible, never dead black)
    z_map = nt.nodes.new("ShaderNodeMapRange")
    z_map.clamp = True
    z_map.inputs["From Min"].default_value = -0.5
    z_map.inputs["From Max"].default_value = 0.75
    nt.links.new(sep.outputs["Z"], z_map.inputs["Value"])

    base_ramp = nt.nodes.new("ShaderNodeValToRGB")
    base_ramp.color_ramp.elements[0].position = 0.0
    base_ramp.color_ramp.elements[0].color = (0.014, 0.036, 0.095, 1.0)
    base_ramp.color_ramp.elements[1].position = 1.0
    base_ramp.color_ramp.elements[1].color = (0.028, 0.068, 0.165, 1.0)
    nt.links.new(z_map.outputs["Result"], base_ramp.inputs["Fac"])

    # Crisp subtle multi-scale starfield (visible both through cavity rear aperture & orbital pullback)
    star1 = nt.nodes.new("ShaderNodeTexVoronoi")
    star1.inputs["Scale"].default_value = 340.0
    nt.links.new(tc.outputs["Generated"], star1.inputs["Vector"])
    s1 = nt.nodes.new("ShaderNodeValToRGB")
    s1.color_ramp.elements[0].position = 0.0
    s1.color_ramp.elements[0].color = (2.8, 2.6, 2.2, 1.0)
    s1.color_ramp.elements[1].position = 0.075
    s1.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(star1.outputs["Distance"], s1.inputs["Fac"])

    star2 = nt.nodes.new("ShaderNodeTexVoronoi")
    star2.inputs["Scale"].default_value = 720.0
    nt.links.new(tc.outputs["Generated"], star2.inputs["Vector"])
    s2 = nt.nodes.new("ShaderNodeValToRGB")
    s2.color_ramp.elements[0].position = 0.0
    s2.color_ramp.elements[0].color = (1.6, 2.0, 2.8, 1.0)
    s2.color_ramp.elements[1].position = 0.065
    s2.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(star2.outputs["Distance"], s2.inputs["Fac"])

    add1 = nt.nodes.new("ShaderNodeMix"); add1.data_type = "RGBA"; add1.blend_type = "ADD"
    add1.inputs["Factor"].default_value = 1.0
    nt.links.new(base_ramp.outputs["Color"], add1.inputs[6])
    nt.links.new(s1.outputs["Color"], add1.inputs[7])

    add2 = nt.nodes.new("ShaderNodeMix"); add2.data_type = "RGBA"; add2.blend_type = "ADD"
    add2.inputs["Factor"].default_value = 0.85
    nt.links.new(add1.outputs[2], add2.inputs[6])
    nt.links.new(s2.outputs["Color"], add2.inputs[7])

    nt.links.new(add2.outputs[2], bg.inputs["Color"])


def build_earth_8k_system(assets_dir, sun_dir_vec, radius=32.0, center=(18.5, 22.0, -28.0)):
    sun_u = sun_dir_vec.normalized()
    root = bpy.data.objects.new("Earth8K_Root", None)
    bpy.context.collection.objects.link(root)
    root.location = center

    bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=radius, location=(0, 0, 0))
    earth = bpy.context.active_object
    earth.name = "Earth8K_Surface"
    earth.parent = root
    smooth_shade(earth)

    mat_e = bpy.data.materials.new("Earth8K_SurfaceMat")
    mat_e.use_nodes = True
    nt = mat_e.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Metallic", 0.0)
    set_bsdf(bsdf, "Coat Weight", 0.22)
    set_bsdf(bsdf, "Coat Roughness", 0.14)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    day_img = nt.nodes.new("ShaderNodeTexImage")
    day_img.image = load_img(find_asset(assets_dir, "earth_day_8k.*", "earth_day_4k.*"), "sRGB")
    night_img = nt.nodes.new("ShaderNodeTexImage")
    night_img.image = load_img(find_asset(assets_dir, "earth_night_8k.*", "earth_night_4k.*"), "sRGB")
    spec_img = nt.nodes.new("ShaderNodeTexImage")
    spec_img.image = load_img(find_asset(assets_dir, "earth_specular_8k.*", "earth_specular_4k.*"), "Non-Color")
    norm_img = nt.nodes.new("ShaderNodeTexImage")
    norm_img.image = load_img(find_asset(assets_dir, "earth_normal_8k.*", "earth_normal_4k.*"), "Non-Color")
    for tn in (day_img, night_img, spec_img, norm_img):
        nt.links.new(tc.outputs["UV"], tn.inputs["Vector"])

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.24
    hsv.inputs["Value"].default_value = 1.08
    nt.links.new(day_img.outputs["Color"], hsv.inputs["Color"])

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["To Min"].default_value = 0.86
    rough_map.inputs["To Max"].default_value = 0.16
    nt.links.new(spec_img.outputs["Color"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.60
    nt.links.new(norm_img.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    dot_sun = nt.nodes.new("ShaderNodeVectorMath")
    dot_sun.operation = "DOT_PRODUCT"
    dot_sun.inputs[1].default_value = tuple(sun_u)
    nt.links.new(geom.outputs["Normal"], dot_sun.inputs[0])

    day_mask = nt.nodes.new("ShaderNodeMapRange")
    day_mask.interpolation_type = "SMOOTHSTEP"
    day_mask.clamp = True
    day_mask.inputs["From Min"].default_value = -0.04
    day_mask.inputs["From Max"].default_value = 0.10
    nt.links.new(dot_sun.outputs["Value"], day_mask.inputs["Value"])

    mix_day = nt.nodes.new("ShaderNodeMix")
    mix_day.data_type = "RGBA"
    mix_day.inputs[6].default_value = (0.012, 0.028, 0.075, 1.0)
    nt.links.new(day_mask.outputs["Result"], mix_day.inputs["Factor"])
    nt.links.new(hsv.outputs["Color"], mix_day.inputs[7])
    nt.links.new(mix_day.outputs[2], bsdf.inputs["Base Color"])

    night_mask = nt.nodes.new("ShaderNodeMapRange")
    night_mask.interpolation_type = "SMOOTHSTEP"
    night_mask.clamp = True
    night_mask.inputs["From Min"].default_value = -0.02
    night_mask.inputs["From Max"].default_value = -0.18
    nt.links.new(dot_sun.outputs["Value"], night_mask.inputs["Value"])

    city_tint = nt.nodes.new("ShaderNodeMix"); city_tint.data_type = "RGBA"; city_tint.blend_type = "MULTIPLY"
    city_tint.inputs["Factor"].default_value = 1.0
    city_tint.inputs[7].default_value = (1.0, 0.72, 0.25, 1.0)
    nt.links.new(night_img.outputs["Color"], city_tint.inputs[6])

    city_scale = nt.nodes.new("ShaderNodeVectorMath"); city_scale.operation = "SCALE"
    nt.links.new(city_tint.outputs[2], city_scale.inputs[0])
    city_s = nt.nodes.new("ShaderNodeMath"); city_s.operation = "MULTIPLY"
    city_s.inputs[1].default_value = 5.5
    nt.links.new(night_mask.outputs["Result"], city_s.inputs[0])
    nt.links.new(city_s.outputs["Value"], city_scale.inputs["Scale"])

    em_in = get_bsdf_input(bsdf, ["Emission Color", "Emission"])
    if em_in:
        nt.links.new(city_scale.outputs["Vector"], em_in)
    set_bsdf(bsdf, "Emission Strength", 1.0)
    earth.data.materials.append(mat_e)

    # 8K Clouds sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=radius * 1.004, location=(0, 0, 0))
    clouds = bpy.context.active_object
    clouds.name = "Earth8K_Clouds"
    clouds.parent = root
    smooth_shade(clouds)

    mat_c = bpy.data.materials.new("Earth8K_CloudsMat")
    mat_c.use_nodes = True
    ntc = mat_c.node_tree
    ntc.nodes.clear()
    out_c = ntc.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = ntc.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf_c, "Roughness", 0.88)
    set_bsdf(bsdf_c, ["Specular IOR Level", "Specular"], 0.04)
    set_bsdf(bsdf_c, "Base Color", (0.96, 0.98, 1.0, 1.0))
    ntc.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])

    tc_c = ntc.nodes.new("ShaderNodeTexCoord")
    img_c = ntc.nodes.new("ShaderNodeTexImage")
    c_path = find_asset(assets_dir, "earth_clouds_8k.*", "earth_clouds_4k.*")
    img_c.image = load_img(c_path, "sRGB")
    ntc.links.new(tc_c.outputs["UV"], img_c.inputs["Vector"])

    # Support both RGB luminance (8k jpg) and Alpha (4k png)
    c_alpha = ntc.nodes.new("ShaderNodeMapRange")
    c_alpha.clamp = True
    c_alpha.inputs["From Min"].default_value = 0.16
    c_alpha.inputs["From Max"].default_value = 0.85
    c_alpha.inputs["To Min"].default_value = 0.0
    c_alpha.inputs["To Max"].default_value = 0.82
    ntc.links.new(img_c.outputs["Color"], c_alpha.inputs["Value"])
    ntc.links.new(c_alpha.outputs["Result"], bsdf_c.inputs["Alpha"])
    clouds.data.materials.append(mat_c)

    # Double-shell feathered Rayleigh atmospheric blue limb (no hard edges!)
    for tag, r_mul, peak, p_in, p_out, fac_m in [
        ("Inner", 1.016, 2.8, 3.2, 1.4, 3.0),
        ("Outer", 1.055, 1.6, 2.2, 2.5, 2.4),
    ]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=radius * r_mul, location=(0, 0, 0))
        atmo = bpy.context.active_object
        atmo.name = f"Earth8K_Atmo_{tag}"
        atmo.parent = root
        atmo.visible_shadow = False
        smooth_shade(atmo)

        mat_a = bpy.data.materials.new(f"EarthAtmo_{tag}")
        mat_a.use_nodes = True
        nta = mat_a.node_tree
        nta.nodes.clear()
        out_a = nta.nodes.new("ShaderNodeOutputMaterial")
        mix_sh = nta.nodes.new("ShaderNodeMixShader")
        tr_sh = nta.nodes.new("ShaderNodeBsdfTransparent")
        em_sh = nta.nodes.new("ShaderNodeEmission")
        em_sh.inputs["Strength"].default_value = peak
        nta.links.new(tr_sh.outputs["BSDF"], mix_sh.inputs[1])
        nta.links.new(em_sh.outputs["Emission"], mix_sh.inputs[2])
        nta.links.new(mix_sh.outputs["Shader"], out_a.inputs["Surface"])

        ga = nta.nodes.new("ShaderNodeNewGeometry")
        dot_nv = nta.nodes.new("ShaderNodeVectorMath"); dot_nv.operation = "DOT_PRODUCT"
        nta.links.new(ga.outputs["Normal"], dot_nv.inputs[0])
        nta.links.new(ga.outputs["Incoming"], dot_nv.inputs[1])
        nv = nta.nodes.new("ShaderNodeMapRange"); nv.clamp = True
        nta.links.new(dot_nv.outputs["Value"], nv.inputs["Value"])

        one_m = nta.nodes.new("ShaderNodeMath"); one_m.operation = "SUBTRACT"; one_m.inputs[0].default_value = 1.0
        nta.links.new(nv.outputs["Result"], one_m.inputs[1])
        pow_in = nta.nodes.new("ShaderNodeMath"); pow_in.operation = "POWER"; pow_in.inputs[1].default_value = p_in
        nta.links.new(one_m.outputs["Value"], pow_in.inputs[0])
        pow_out = nta.nodes.new("ShaderNodeMath"); pow_out.operation = "POWER"; pow_out.inputs[1].default_value = p_out
        nta.links.new(nv.outputs["Result"], pow_out.inputs[0])
        bell = nta.nodes.new("ShaderNodeMath"); bell.operation = "MULTIPLY"
        nta.links.new(pow_in.outputs["Value"], bell.inputs[0])
        nta.links.new(pow_out.outputs["Value"], bell.inputs[1])

        dot_sa = nta.nodes.new("ShaderNodeVectorMath"); dot_sa.operation = "DOT_PRODUCT"; dot_sa.inputs[1].default_value = tuple(sun_u)
        nta.links.new(ga.outputs["Normal"], dot_sa.inputs[0])
        sf = nta.nodes.new("ShaderNodeMapRange"); sf.interpolation_type = "SMOOTHSTEP"; sf.clamp = True
        sf.inputs["From Min"].default_value = -0.22; sf.inputs["From Max"].default_value = 0.55
        sf.inputs["To Min"].default_value = 0.12; sf.inputs["To Max"].default_value = 1.0
        nta.links.new(dot_sa.outputs["Value"], sf.inputs["Value"])

        col_r = nta.nodes.new("ShaderNodeValToRGB")
        col_r.color_ramp.elements[0].position = 0.10; col_r.color_ramp.elements[0].color = (0.08, 0.34, 0.90, 1.0)
        m1 = col_r.color_ramp.elements.new(0.55); m1.color = (0.24, 0.72, 1.0, 1.0)
        col_r.color_ramp.elements[-1].position = 0.95; col_r.color_ramp.elements[-1].color = (0.62, 0.90, 1.0, 1.0)
        nta.links.new(sf.outputs["Result"], col_r.inputs["Fac"])
        nta.links.new(col_r.outputs["Color"], em_sh.inputs["Color"])

        f1 = nta.nodes.new("ShaderNodeMath"); f1.operation = "MULTIPLY"
        nta.links.new(bell.outputs["Value"], f1.inputs[0]); nta.links.new(sf.outputs["Result"], f1.inputs[1])
        f2 = nta.nodes.new("ShaderNodeMath"); f2.operation = "MULTIPLY"; f2.inputs[1].default_value = fac_m
        nta.links.new(f1.outputs["Value"], f2.inputs[0])
        fc = nta.nodes.new("ShaderNodeClamp")
        nta.links.new(f2.outputs["Value"], fc.inputs["Value"])
        nta.links.new(fc.outputs["Result"], mix_sh.inputs["Fac"])
        atmo.data.materials.append(mat_a)

    return root, earth, clouds


# ---------------------------------------------------------------------------
# 5. Precision Rubidium Optical Cavity + Beidou-3 Satellite Bus
# ---------------------------------------------------------------------------
def create_annular_plate(name, outer_half_w, outer_half_h, inner_r, thickness, segs=64):
    """Creates a clean rectangular plate with a real circular viewport hole (no camera blocking!)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    outer_verts = []
    inner_verts = []
    for i in range(segs):
        ang = (i / float(segs)) * math.tau
        ca, sa = math.cos(ang), math.sin(ang)
        # Project ray onto rectangle boundary [-outer_half_w..+w, -outer_half_h..+h]
        tx = outer_half_w / max(1e-6, abs(ca))
        tz = outer_half_h / max(1e-6, abs(sa))
        t_rect = min(tx, tz)
        ox, oz = ca * t_rect, sa * t_rect
        ix, iz = ca * inner_r, sa * inner_r
        outer_verts.append((bm.verts.new((ox, -thickness * 0.5, oz)), bm.verts.new((ox, thickness * 0.5, oz))))
        inner_verts.append((bm.verts.new((ix, -thickness * 0.5, iz)), bm.verts.new((ix, thickness * 0.5, iz))))

    for i in range(segs):
        j = (i + 1) % segs
        # Front face (-Y) & Back face (+Y)
        bm.faces.new((inner_verts[i][0], outer_verts[i][0], outer_verts[j][0], inner_verts[j][0]))
        bm.faces.new((inner_verts[j][1], outer_verts[j][1], outer_verts[i][1], inner_verts[i][1]))
        # Inner bore wall & outer rim wall
        bm.faces.new((inner_verts[i][1], inner_verts[i][0], inner_verts[j][0], inner_verts[j][1]))
        bm.faces.new((outer_verts[i][0], outer_verts[i][1], outer_verts[j][1], outer_verts[j][0]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_atomic_clock_and_beidou_sat(assets_dir):
    sat_root = bpy.data.objects.new("Beidou3_AtomicClock_Sat", None)
    bpy.context.collection.objects.link(sat_root)

    mat_ti = make_textured_metal_plate_material("CavityTitanium", assets_dir, tint=(0.48, 0.52, 0.58), scale=2.2, rough_bias=0.26)
    mat_brass_housing = make_textured_metal_plate_material("CavityWarmBrassTi", assets_dir, tint=(0.76, 0.62, 0.36), scale=2.4, rough_bias=0.22)
    mat_gunmetal = make_textured_metal_plate_material("CavityGunmetal", assets_dir, tint=(0.14, 0.17, 0.22), scale=2.6, rough_bias=0.30)
    mat_copper = make_pbr_metal("HelmholtzCopper", (0.86, 0.42, 0.18), rough=0.20, metal=1.0, coat=0.25, aniso=0.55)
    mat_bolt = make_pbr_metal("MachinedBoltSteel", (0.72, 0.76, 0.82), rough=0.18, metal=0.95, coat=0.3)
    mat_sapphire = make_sapphire_glass_material()
    mat_gold_mli = make_gold_mli_material()
    mat_solar = make_solar_panel_material()
    mat_alu = make_pbr_metal("BDS3_AluTruss", (0.78, 0.82, 0.88), rough=0.22, metal=0.94, coat=0.3)
    mat_cyan_led = make_emissive_mat("BDS3_HelixTip", (0.24, 0.88, 1.0), strength=5.0)

    def link_part(obj, mat, split_deg=32):
        obj.parent = sat_root
        obj.data.materials.append(mat)
        smooth_shade(obj, split_deg=split_deg)
        return obj

    # ------------------------------------------------------------------
    # A. Rubidium Laser Atomic Clock Optical Cavity (centered at 0,0,0)
    # ------------------------------------------------------------------
    # 1. Sapphire Glass Vacuum Sphere (hollow double wall IOR 1.77)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.24, location=(0, 0, 0))
    sapphire = bpy.context.active_object
    sapphire.name = "SapphireVacuumCell"
    sapphire.visible_shadow = False
    sol = sapphire.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.024
    sol.offset = -1.0
    link_part(sapphire, mat_sapphire, split_deg=None)

    # Top/bottom/right machined titanium-brass collar ports on the sapphire cell
    for loc, rot, r, d in [
        ((0, 0, -0.27), (0, 0, 0), 0.068, 0.12),
        ((0, 0,  0.26), (0, 0, 0), 0.056, 0.08),
        ((0.26, 0, 0), (0, math.pi * 0.5, 0), 0.072, 0.09),
    ]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r, depth=d, location=loc, rotation=rot)
        link_part(bpy.context.active_object, mat_brass_housing, split_deg=30)

    # Right micrometer threaded adjustment shaft (matches f0200.jpg right side!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.022, depth=0.38, location=(0.45, 0, 0), rotation=(0, math.pi * 0.5, 0))
    link_part(bpy.context.active_object, mat_bolt, split_deg=30)
    for ti in range(6):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.029, minor_radius=0.007, location=(0.33 + ti * 0.032, 0, 0), rotation=(0, math.pi * 0.5, 0))
        link_part(bpy.context.active_object, mat_bolt, split_deg=None)

    # 2. Pulsing Luminescent Rubidium Quantum Cloud (Principled Volume + glowing core)
    mat_rb_vol = bpy.data.materials.new("RubidiumQuantumVolume")
    mat_rb_vol.use_nodes = True
    ntv = mat_rb_vol.node_tree
    ntv.nodes.clear()
    out_v = ntv.nodes.new("ShaderNodeOutputMaterial")
    pv = ntv.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.35, 0.88, 1.0, 1.0)
    pv.inputs["Density"].default_value = 0.55
    pv.inputs["Emission Color"].default_value = (1.0, 0.78, 0.30, 1.0)
    pv.inputs["Emission Strength"].default_value = 3.2
    ntv.links.new(pv.outputs["Volume"], out_v.inputs["Volume"])

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.072, location=(0, 0, 0))
    rb_cloud = bpy.context.active_object
    rb_cloud.name = "RubidiumQuantumCloud"
    rb_cloud.visible_shadow = False
    link_part(rb_cloud, mat_rb_vol, split_deg=None)

    mat_rb_core = make_emissive_mat("RubidiumCorePlasma", (1.0, 0.82, 0.34), strength=9.0)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.018, location=(0, 0, 0))
    rb_core = bpy.context.active_object
    rb_core.name = "RubidiumCore"
    link_part(rb_core, mat_rb_core, split_deg=None)

    # Subtle internal optical quantum light illuminating cavity walls warmly & cyan
    pt_core_d = bpy.data.lights.new("QuantumCloudLight", type="POINT")
    pt_core_d.energy = 8.0
    pt_core_d.color = (1.0, 0.76, 0.34)
    pt_core_d.shadow_soft_size = 0.08
    pt_core = bpy.data.objects.new("QuantumCloudLight", pt_core_d)
    pt_core.location = (0.0, -0.05, 0.0)
    pt_core.parent = sat_root
    bpy.context.collection.objects.link(pt_core)

    # 3. Volumetric Cyan-Gold Laser Standing-Wave Beams (Vertical & Horizontal)
    def build_laser_beam(name, length, radius_core, radius_vol, rot_eul):
        # Inner bright laser standing-wave filament
        mat_l = bpy.data.materials.new(f"{name}_CoreMat")
        mat_l.use_nodes = True
        ntl = mat_l.node_tree
        ntl.nodes.clear()
        out_l = ntl.nodes.new("ShaderNodeOutputMaterial")
        mix_l = ntl.nodes.new("ShaderNodeMixShader")
        tr_l = ntl.nodes.new("ShaderNodeBsdfTransparent")
        em_l = ntl.nodes.new("ShaderNodeEmission")
        em_l.inputs["Color"].default_value = (1.0, 0.76, 0.24, 1.0)
        ntl.links.new(tr_l.outputs["BSDF"], mix_l.inputs[1])
        ntl.links.new(em_l.outputs["Emission"], mix_l.inputs[2])
        ntl.links.new(mix_l.outputs["Shader"], out_l.inputs["Surface"])

        # Standing wave nodal pattern along local Z
        tc_l = ntl.nodes.new("ShaderNodeTexCoord")
        wave_l = ntl.nodes.new("ShaderNodeTexWave")
        wave_l.wave_type = "BANDS"
        wave_l.bands_direction = "Z"
        wave_l.inputs["Scale"].default_value = 22.0
        ntl.links.new(tc_l.outputs["Object"], wave_l.inputs["Vector"])

        str_map = ntl.nodes.new("ShaderNodeMapRange")
        str_map.inputs["To Min"].default_value = 3.2
        str_map.inputs["To Max"].default_value = 11.5
        ntl.links.new(wave_l.outputs["Fac"], str_map.inputs["Value"])
        ntl.links.new(str_map.outputs["Result"], em_l.inputs["Strength"])

        lw = ntl.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        inv_f = ntl.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.inputs[0].default_value = 1.0
        ntl.links.new(lw.outputs["Facing"], inv_f.inputs[1])
        ntl.links.new(inv_f.outputs["Value"], mix_l.inputs["Fac"])

        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=radius_core, depth=length, location=(0, 0, 0), rotation=rot_eul)
        core_obj = bpy.context.active_object
        core_obj.name = f"{name}_Core"
        core_obj.visible_shadow = False
        link_part(core_obj, mat_l, split_deg=None)

        # Outer soft volumetric cyan-gold glow sleeve
        mat_lv = bpy.data.materials.new(f"{name}_VolMat")
        mat_lv.use_nodes = True
        ntlv = mat_lv.node_tree
        ntlv.nodes.clear()
        out_lv = ntlv.nodes.new("ShaderNodeOutputMaterial")
        pvl = ntlv.nodes.new("ShaderNodeVolumePrincipled")
        pvl.inputs["Color"].default_value = (0.35, 0.85, 1.0, 1.0)
        pvl.inputs["Density"].default_value = 0.14
        pvl.inputs["Emission Color"].default_value = (1.0, 0.72, 0.24, 1.0)
        pvl.inputs["Emission Strength"].default_value = 1.6
        ntlv.links.new(pvl.outputs["Volume"], out_lv.inputs["Volume"])

        bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=radius_vol, depth=length, location=(0, 0, 0), rotation=rot_eul)
        vol_obj = bpy.context.active_object
        vol_obj.name = f"{name}_Vol"
        vol_obj.visible_shadow = False
        link_part(vol_obj, mat_lv, split_deg=None)
        return em_l, pvl

    laser_v_em, laser_v_pv = build_laser_beam("LaserBeamVert", 1.15, 0.007, 0.034, (0, 0, 0))
    laser_h_em, laser_h_pv = build_laser_beam("LaserBeamHoriz", 1.25, 0.006, 0.030, (0, math.pi * 0.5, 0))

    # Left & Top optical laser emitter collimator housings
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.14, depth=0.12, location=(-0.60, 0, 0), rotation=(0, math.pi * 0.5, 0))
    link_part(bpy.context.active_object, mat_brass_housing, split_deg=30)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.12, depth=0.10, location=(0, 0, 0.54))
    link_part(bpy.context.active_object, mat_brass_housing, split_deg=30)

    # 4. Wound Copper Helmholtz Coils (lower-left hero coil stack like f0200.jpg + balancing upper coil)
    coil_center = (-0.33, -0.14, -0.32)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.048, depth=0.28, location=(coil_center[0], coil_center[1], coil_center[2] + 0.08))
    link_part(bpy.context.active_object, mat_brass_housing, split_deg=30)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.035, depth=0.04, location=(coil_center[0], coil_center[1], coil_center[2] + 0.23))
    link_part(bpy.context.active_object, mat_bolt, split_deg=25)
    for w_i in range(11):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.135, minor_radius=0.011,
            major_segments=48, minor_segments=14,
            location=(coil_center[0], coil_center[1], coil_center[2] - 0.03 + w_i * 0.022),
        )
        link_part(bpy.context.active_object, mat_copper, split_deg=None)

    # 5. Machined Optical Cavity Chassis, Floor Pockets, Chamfered Hex Bolts & Conduits
    def add_cav_box(nm, loc, dims, mat, bev=0.012):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        o = bpy.context.active_object
        o.name = nm
        o.scale = dims
        bpy.ops.object.transform_apply(scale=True)
        if bev > 0:
            bv = o.modifiers.new("Bevel", "BEVEL")
            bv.width = bev
            bv.segments = 2
        return link_part(o, mat, split_deg=28)

    # Machined floor bench & upper structural bridge
    add_cav_box("CavityBenchFloor", (0, 0.05, -0.46), (1.36, 1.32, 0.16), mat_brass_housing)
    add_cav_box("CavityBenchTop", (0, 0.05, 0.58), (1.36, 1.32, 0.12), mat_brass_housing)
    add_cav_box("CavityWallLeft", (-0.68, 0.05, 0.06), (0.14, 1.32, 1.12), mat_brass_housing)
    add_cav_box("CavityWallRight", (0.68, 0.05, 0.06), (0.14, 1.32, 1.12), mat_brass_housing)

    # Secondary inner titanium optical ring frame inside cavity (depth framing in f0720.jpg)
    inner_ring = create_annular_plate("CavityInnerRing", 1.18, 1.18, 0.56, 0.07, segs=56)
    inner_ring.location = (0, -0.68, 0)
    link_part(inner_ring, mat_ti, split_deg=30)

    # Rear cavity frame with wide central window opening onto starfield (matches f0200 & f0720!)
    rear_plate = create_annular_plate("CavityRearWindow", 1.30, 1.30, 0.62, 0.10, segs=56)
    rear_plate.location = (0, 1.24, 0)
    link_part(rear_plate, mat_gunmetal, split_deg=30)

    # Chamfered hex socket bolts on floor & inner ring
    bolt_coords = [
        (-0.48, -0.45, -0.37), (0.48, -0.45, -0.37),
        (-0.18, -0.50, -0.37), (0.22, -0.50, -0.37),
        (-0.52, -0.15, -0.37), (0.52, -0.15, -0.37),
    ]
    for bi, bpos in enumerate(bolt_coords):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.022, depth=0.022, location=bpos)
        link_part(bpy.context.active_object, mat_bolt, split_deg=20)

    # Fine copper wiring conduits along left & top cavity walls
    for cy_off in (-0.36, -0.28):
        cd = bpy.data.curves.new(f"CavityConduit_{cy_off}", type="CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.008
        sp = cd.splines.new("BEZIER")
        sp.bezier_points.add(3)
        for bp, co in zip(sp.bezier_points, [(-0.56, cy_off, -0.36), (-0.58, cy_off, 0.0), (-0.56, cy_off, 0.42), (-0.25, cy_off, 0.50)]):
            bp.co = co; bp.handle_left_type = "AUTO"; bp.handle_right_type = "AUTO"
        co_obj = bpy.data.objects.new(f"CavityConduit_{cy_off}", cd)
        bpy.context.collection.objects.link(co_obj)
        co_obj.parent = sat_root
        co_obj.data.materials.append(mat_copper)

    # ------------------------------------------------------------------
    # B. Beidou-3 Gold MLI Bus + Circular Machined Viewport Flange (f0720)
    # ------------------------------------------------------------------
    # Outer Gold MLI walls enclosing bus (leaving front -Y viewport wide open!)
    add_cav_box("BusTopMLI", (0, 0, 1.38), (2.56, 2.52, 0.18), mat_gold_mli, bev=0.05)
    add_cav_box("BusBottomMLI", (0, 0, -1.38), (2.56, 2.52, 0.18), mat_gold_mli, bev=0.05)
    add_cav_box("BusLeftMLI", (-1.22, 0, 0), (0.18, 2.52, 2.68), mat_gold_mli, bev=0.05)
    add_cav_box("BusRightMLI", (1.22, 0, 0), (0.18, 2.52, 2.68), mat_gold_mli, bev=0.05)

    # Front Gold MLI plate with circular aperture (radius 0.80m) at y = -1.24m
    front_mli = create_annular_plate("BusFrontMLI_Viewport", 1.28, 1.36, 0.80, 0.09, segs=64)
    front_mli.location = (0, -1.24, 0)
    link_part(front_mli, mat_gold_mli, split_deg=35)

    # Machined Titanium Viewport Flange Ring + 18 Recessed Bolts (f0720.jpg hero frame!)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.84, minor_radius=0.065, major_segments=64, minor_segments=18, location=(0, -1.30, 0), rotation=(math.pi * 0.5, 0, 0))
    link_part(bpy.context.active_object, mat_ti, split_deg=None)

    for b_idx in range(18):
        ang = (b_idx / 18.0) * math.tau
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.022, depth=0.03, location=(math.cos(ang) * 0.84, -1.36, math.sin(ang) * 0.84), rotation=(math.pi * 0.5, 0, 0))
        link_part(bpy.context.active_object, mat_bolt, split_deg=25)

    # 4 Corner titanium rails & RCS attitude thruster nozzles (f0720.jpg corners!)
    for sx in (-1.26, 1.26):
        for sz in (-1.38, 1.38):
            add_cav_box(f"CornerRail_{sx}_{sz}", (sx, 0, sz), (0.12, 2.58, 0.12), mat_alu, bev=0.02)
            bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=0.11, radius2=0.045, depth=0.28, location=(sx * 0.82, -1.42, sz * 0.84), rotation=(math.pi * 0.5, 0, 0))
            link_part(bpy.context.active_object, mat_gunmetal, split_deg=35)

    # ------------------------------------------------------------------
    # C. Earth-Facing Circular L-Band Helical Antenna Array (on -Z nadir face, f1200)
    # ------------------------------------------------------------------
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.02, depth=0.14, location=(0, 0, -1.55))
    link_part(bpy.context.active_object, mat_gold_mli, split_deg=30)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.02, minor_radius=0.045, major_segments=48, minor_segments=12, location=(0, 0, -1.55))
    link_part(bpy.context.active_object, mat_alu, split_deg=None)

    # Concentric helical phased-array elements & sub-dishes
    for sx, sy, sr in [(-0.38, -0.32, 0.24), (0.38, -0.32, 0.24), (-0.38, 0.36, 0.22), (0.38, 0.36, 0.22), (0.0, 0.0, 0.16)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=sr, depth=0.08, location=(sx, sy, -1.64))
        link_part(bpy.context.active_object, mat_brass_housing, split_deg=30)
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.045, depth=0.24, location=(sx, sy, -1.76))
        link_part(bpy.context.active_object, mat_gold_mli, split_deg=30)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.032, location=(sx, sy, -1.89))
        link_part(bpy.context.active_object, mat_cyan_led, split_deg=None)

    # ------------------------------------------------------------------
    # D. Left & Right Aluminum Lattice Trusses + 3-Panel Cobalt Solar Wings
    # ------------------------------------------------------------------
    for side in (-1, 1):
        # Lattice deployment yoke truss (matches f0720.jpg & f1200.jpg)
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.12, depth=0.30, location=(side * 1.42, 0, 0), rotation=(0, math.pi * 0.5, 0))
        link_part(bpy.context.active_object, mat_gunmetal, split_deg=30)
        for dy in (-0.28, 0.28):
            bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.036, depth=1.38, location=(side * 1.98, dy * 0.55, 0), rotation=(0, math.pi * 0.5, side * -dy * 0.42))
            link_part(bpy.context.active_object, mat_alu, split_deg=30)

        panel_tilt = 0.85
        for p in range(3):
            px = side * (3.42 + p * 1.66)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, 0, 0), rotation=(panel_tilt, 0, 0))
            fr = bpy.context.active_object
            fr.scale = (1.56, 1.56, 0.05)
            link_part(fr, mat_alu, split_deg=25)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, 0, 0), rotation=(panel_tilt, 0, 0))
            cell = bpy.context.active_object
            cell.scale = (1.46, 1.46, 0.064)
            link_part(cell, mat_solar, split_deg=25)

    # Subtle side-raking warm interior fill (avoids white square reflection on sapphire top!)
    area_cav = bpy.data.lights.new("CavitySideFill", type="AREA")
    area_cav.energy = 11.0
    area_cav.size = 0.28
    area_cav.color = (1.0, 0.86, 0.66)
    area_cav_o = bpy.data.objects.new("CavitySideFill", area_cav)
    area_cav_o.location = (-0.42, -0.58, 0.36)
    area_cav_o.rotation_euler = (Vector((0, 0, -0.1)) - area_cav_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
    area_cav_o.parent = sat_root
    bpy.context.collection.objects.link(area_cav_o)

    # Cool steel-blue right interior rim fill so cavity dark walls stay luminous
    area_cav_r = bpy.data.lights.new("CavityRightRimFill", type="AREA")
    area_cav_r.energy = 8.5
    area_cav_r.size = 0.35
    area_cav_r.color = (0.42, 0.76, 1.0)
    area_cav_ro = bpy.data.objects.new("CavityRightRimFill", area_cav_r)
    area_cav_ro.location = (0.46, -0.56, -0.18)
    area_cav_ro.rotation_euler = (Vector((0, 0, 0.05)) - area_cav_ro.location).normalized().to_track_quat("-Z", "Y").to_euler()
    area_cav_ro.parent = sat_root
    bpy.context.collection.objects.link(area_cav_ro)

    # Soft front fill on titanium viewport flange & outer gold MLI foil
    flange_fill = bpy.data.lights.new("ViewportFrontFill", type="AREA")
    flange_fill.energy = 36.0
    flange_fill.size = 2.8
    flange_fill.color = (0.76, 0.88, 1.0)
    ff_o = bpy.data.objects.new("ViewportFrontFill", flange_fill)
    ff_o.location = (-1.6, -4.2, 1.2)
    ff_o.rotation_euler = (Vector((0, -1.3, 0)) - ff_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
    ff_o.parent = sat_root
    bpy.context.collection.objects.link(ff_o)

    return sat_root, rb_cloud, rb_core, laser_v_em, laser_h_em, pt_core_d


# ---------------------------------------------------------------------------
# 6. Luxurious Glowing Golden Relativistic Spacetime Geodesic Filaments
# ---------------------------------------------------------------------------
def build_spacetime_geodesic_filaments(earth_center=(18.5, 22.0, -28.0)):
    """
    Fine luminous golden-cyan geodesic light threads around the satellite's orbital
    gravitational curvature shell (replaces cheap wireframe funnel forever!).
    """
    geo_root = bpy.data.objects.new("SpacetimeGeodesicFilaments", None)
    bpy.context.collection.objects.link(geo_root)

    mat_geo = bpy.data.materials.new("GeodesicLightFilament")
    mat_geo.use_nodes = True
    nt = mat_geo.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    tr_sh = nt.nodes.new("ShaderNodeBsdfTransparent")
    em_sh = nt.nodes.new("ShaderNodeEmission")
    em_sh.inputs["Color"].default_value = (1.0, 0.76, 0.28, 1.0)
    em_sh.inputs["Strength"].default_value = 2.4
    nt.links.new(tr_sh.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em_sh.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Animated master visibility factor (0 during 0-14s cavity shot, subtle 0.24 in orbital phase!)
    alpha_node = nt.nodes.new("ShaderNodeValue")
    alpha_node.outputs[0].default_value = 0.0

    # Fade filament smoothly toward its ends using UV.x
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    end_fade = nt.nodes.new("ShaderNodeMapRange")
    end_fade.interpolation_type = "SMOOTHSTEP"
    end_fade.clamp = True
    # sin-like arch: map dist from 0.5
    sub_half = nt.nodes.new("ShaderNodeMath"); sub_half.operation = "SUBTRACT"; sub_half.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], sub_half.inputs[0])
    abs_u = nt.nodes.new("ShaderNodeMath"); abs_u.operation = "ABSOLUTE"
    nt.links.new(sub_half.outputs["Value"], abs_u.inputs[0])
    end_fade.inputs["From Min"].default_value = 0.12
    end_fade.inputs["From Max"].default_value = 0.50
    end_fade.inputs["To Min"].default_value = 1.0
    end_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(abs_u.outputs["Value"], end_fade.inputs["Value"])

    mul_a = nt.nodes.new("ShaderNodeMath"); mul_a.operation = "MULTIPLY"
    nt.links.new(end_fade.outputs["Result"], mul_a.inputs[0])
    nt.links.new(alpha_node.outputs[0], mul_a.inputs[1])
    nt.links.new(mul_a.outputs["Value"], mix_sh.inputs["Fac"])

    ec = Vector(earth_center)
    to_sat = (Vector((0, 0, 0)) - ec).normalized()
    tangent_a = to_sat.cross(Vector((0, 0, 1))).normalized()
    tangent_b = to_sat.cross(tangent_a).normalized()

    # Place ultra-fine geodesic light threads hugging Earth's orbital well BEHIND the satellite (never blocking foreground!)
    earth_r_base = (Vector((0, 0, 0)) - ec).length - 7.0
    for idx in range(10):
        lat_off = (idx - 4.5) * 0.055
        cd = bpy.data.curves.new(f"GeodesicThread_{idx}", type="CURVE")
        cd.dimensions = "3D"
        cd.resolution_u = 48
        cd.bevel_depth = 0.0045
        cd.bevel_resolution = 3
        sp = cd.splines.new("POLY")
        n_pts = 41
        sp.points.add(n_pts - 1)
        for k in range(n_pts):
            u = (k / float(n_pts - 1)) - 0.5
            ang = u * 0.65
            r_shell = earth_r_base - 0.65 * math.exp(-(u * 4.5) ** 2) + abs(lat_off) * 1.8
            dir_v = (to_sat * math.cos(ang) + tangent_a * math.sin(ang) + tangent_b * lat_off).normalized()
            pt = ec + dir_v * r_shell
            sp.points[k].co = (pt.x, pt.y, pt.z, 1.0)
        obj = bpy.data.objects.new(f"GeodesicThread_{idx}", cd)
        bpy.context.collection.objects.link(obj)
        obj.parent = geo_root
        obj.visible_shadow = False
        obj.data.materials.append(mat_geo)

    return geo_root, alpha_node


# ---------------------------------------------------------------------------
# 7. Scene Assembly, Single-Take Camera Choreography & Rendering
# ---------------------------------------------------------------------------
def build_and_render(args):
    assets_dir = os.path.abspath(args.assets_dir) if args.assets_dir else resolve_default_assets_dir()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_gpu(scene, args)
    setup_compositor(scene)
    setup_cosmic_space_world(scene, brightness=1.18)

    sun_dir = Vector((-0.86, 0.22, 0.46)).normalized()
    sun_d = bpy.data.lights.new("OrbitalSolarKey", type="SUN")
    sun_d.energy = 4.6
    sun_d.color = (1.0, 0.94, 0.86)
    sun_d.angle = math.radians(1.1)
    sun_o = bpy.data.objects.new("OrbitalSolarKey", sun_d)
    sun_o.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()
    bpy.context.collection.objects.link(sun_o)

    # Subtle blue Earthshine fill light from lower-right
    earth_fill = bpy.data.lights.new("EarthshineFill", type="AREA")
    earth_fill.energy = 520.0
    earth_fill.size = 16.0
    earth_fill.color = (0.34, 0.74, 1.0)
    ef_o = bpy.data.objects.new("EarthshineFill", earth_fill)
    ef_o.location = (10.0, 6.0, -12.0)
    ef_o.rotation_euler = (Vector((0, 0, 0)) - ef_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ef_o)

    earth_center = (24.0, 32.0, -34.0)
    earth_root, earth_surf, earth_clouds = build_earth_8k_system(assets_dir, sun_dir, radius=38.0, center=earth_center)
    earth_surf.rotation_euler = (math.radians(-22), math.radians(14), math.radians(-52))
    earth_clouds.rotation_euler = (math.radians(-22), math.radians(14), math.radians(-48))

    sat_root, rb_cloud, rb_core, laser_v_em, laser_h_em, pt_core_d = build_atomic_clock_and_beidou_sat(assets_dir)
    geo_root, geo_alpha_node = build_spacetime_geodesic_filaments(earth_center=earth_center)

    # Camera setup: 0.03m clip_start for crisp sapphire macro without clipping
    cam_data = bpy.data.cameras.new("Act03RelativityCam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_data.clip_start = 0.03
    cam_data.clip_end = 600.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 4.8
    cam_obj = bpy.data.objects.new("Act03RelativityCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Unbroken 24-second single-take spline control points
    # 0-10s: inside cavity macro (y ~ -0.78..-0.95)
    # 10-16s: pull straight through circular viewport flange (y=-1.30) to y=-4.8
    # 16-24s: sweeping arc out to (-6.2, -11.4, 2.2) showing full BDS-3 + Earth + geodesic filaments
    cam_pos_pts_stage2_3 = [
        Vector((-0.04, -1.16, 0.02)),   # t=10s exit start
        Vector((0.02, -2.35, 0.06)),    # passing cleanly through circular viewport flange
        Vector((0.25, -4.60, 0.25)),    # t=14-15s viewport + MLI framing (f0720)
        Vector((-2.80, -8.80, 1.25)),   # t=18s clearing solar wing
        Vector((-6.10, -11.60, 2.25)),  # t=22-24s full hero satellite + 8K Earth (f1200)
        Vector((-6.80, -12.30, 2.60)),
    ]

    prev_eul = None
    for fnum in range(1, TOTAL_FRAMES + 1):
        t = (fnum - 1) / float(FPS)

        # Gentle Earth rotation
        earth_surf.rotation_euler = (math.radians(-22), math.radians(14), math.radians(-52 + t * 0.45))
        earth_clouds.rotation_euler = (math.radians(-22), math.radians(14), math.radians(-48 + t * 0.62))
        earth_surf.keyframe_insert("rotation_euler", frame=fnum)
        earth_clouds.keyframe_insert("rotation_euler", frame=fnum)

        # Rubidium quantum cloud + laser optical pulse (1.5 Hz gentle precision breathing)
        pulse = 0.5 + 0.5 * math.sin(t * math.tau * 1.5)
        rb_scale = 0.92 + 0.16 * pulse
        rb_cloud.scale = (rb_scale, rb_scale, rb_scale)
        rb_cloud.keyframe_insert("scale", frame=fnum)
        rb_core.scale = (0.88 + 0.24 * pulse,) * 3
        rb_core.keyframe_insert("scale", frame=fnum)
        pt_core_d.energy = 6.5 + 4.5 * pulse
        pt_core_d.keyframe_insert("energy", frame=fnum)

        # Satellite graceful hero banking after clearing the viewport (t >= 13.0s) so L-band nadir dish & solar wings show!
        bank_u = ease_in_out_cubic(clamp((t - 13.0) / 10.5))
        sat_root.rotation_euler = (
            math.radians(-22.0 * bank_u),
            math.radians(16.0 * bank_u),
            math.radians(-30.0 * bank_u),
        )
        sat_root.keyframe_insert("rotation_euler", frame=fnum)

        # Spacetime geodesic filaments fade in subtly in orbital phase (14s -> 18s)
        geo_alpha_node.outputs[0].default_value = 0.28 * smoothstep(14.0, 18.0, t)
        geo_alpha_node.outputs[0].keyframe_insert("default_value", frame=fnum)

        # Camera position, target & focal length
        if t < 10.0:
            u1 = t / 10.0
            cam_pos = Vector((
                lerp(0.06, -0.04, ease_in_out_cubic(u1)) + 0.02 * math.sin(t * 0.45),
                lerp(-0.96, -1.16, ease_in_out_cubic(u1)),
                lerp(0.00, 0.02, ease_in_out_cubic(u1)) + 0.015 * math.cos(t * 0.38),
            ))
            cam_tgt = Vector((0.0, 0.0, -0.04))
            lens_mm = lerp(40.0, 38.0, ease_in_out_cubic(u1))
            fstop = 4.2
        else:
            u2 = (t - 10.0) / 14.0
            cam_pos = catmull_rom_vec(cam_pos_pts_stage2_3, u2)
            # Target drifts gently from sapphire core (0,0,0) toward satellite+Earth balance (1.2, 1.5, -0.9)
            tgt_u = ease_in_out_cubic(clamp((t - 15.0) / 8.5))
            cam_tgt = Vector((lerp(0.0, 1.35, tgt_u), lerp(0.0, 1.80, tgt_u), lerp(-0.04, -0.95, tgt_u)))
            lens_mm = lerp(38.0, 34.0, ease_in_out_cubic(u2))
            fstop = lerp(4.0, 8.0, ease_in_out_cubic(clamp((t - 10.0) / 6.0)))

        cam_obj.location = cam_pos
        cam_obj.keyframe_insert("location", frame=fnum)

        q = (cam_tgt - cam_pos).normalized().to_track_quat("-Z", "Y")
        eul = q.to_euler("XYZ", prev_eul) if prev_eul is not None else q.to_euler("XYZ")
        prev_eul = eul.copy()
        cam_obj.rotation_euler = eul
        cam_obj.keyframe_insert("rotation_euler", frame=fnum)

        cam_data.lens = lens_mm
        cam_data.keyframe_insert("lens", frame=fnum)
        cam_data.dof.focus_distance = max(0.3, (Vector((0, 0, 0)) - cam_pos).length)
        cam_data.dof.aperture_fstop = fstop
        cam_data.dof.keyframe_insert("focus_distance", frame=fnum)
        cam_data.dof.keyframe_insert("aperture_fstop", frame=fnum)

    for obj in [earth_surf, earth_clouds, rb_cloud, rb_core, sat_root, cam_obj]:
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

    print(f"[build_atomic_clock_cycles] Rendering {len(frame_list)} frame(s) -> {out_dir}")
    for i, fnum in enumerate(frame_list, 1):
        scene.frame_set(fnum)
        out_path = os.path.join(out_dir, f"f{fnum:04d}.jpg")
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        if i == 1 or i % 20 == 0 or i == len(frame_list):
            print(f"[build_atomic_clock_cycles] Progress {i}/{len(frame_list)}: {out_path}", flush=True)

    print("[build_atomic_clock_cycles] ALL DONE.")


if __name__ == "__main__":
    build_and_render(parse_args())
