#!/usr/bin/env python3
"""Generate a high-precision Z-up 3D GLB model of the Shark UR2360EE motherboard
from board_data.json + top_unplugged.jpg + bot_board_readable.jpg.

Coordinate convention (glTF 2.0 right-handed, Z-up CAD framing for Adom Babylon 9.5):
  - Units: meters (1 board-px = 0.125 mm = 0.000125 m; PCB thickness = 1.6 mm = 0.0016 m)
  - Board centered at (X=0, Y=0), Top face at Z = +0.0008 m, Bottom face at Z = -0.0008 m
  - Top photo pixel (px, py) -> X = (px - W/2)*S, Y = (H/2 - py)*S
  - Bottom face uses bot_board_readable.jpg with u = px/W, v = 1.0 - py/H so labels
    read right-side-up (un-mirrored) when orbiting underneath the board!
"""
import io
import json
import math
import os
import struct
import numpy as np
import mapbox_earcut as earcut
from PIL import Image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "board_data.json")
TOP_IMG_PATH = os.path.join(BASE_DIR, "assets", "top_unplugged.jpg")
TOP_IMG_FALLBACK = os.path.join(BASE_DIR, "assets", "top_board.jpg")
BOT_IMG_PATH = os.path.join(BASE_DIR, "assets", "bot_board_readable.jpg")
OUT_GLB = os.path.join(BASE_DIR, "assets", "shark_board_3d.glb")

# Calibrated from U2001 (GD32F303VET6 LQFP-100 = 14x14mm -> ~120px) & C2505 (6.3mm -> 54px)
MM_PER_PX = 0.125
M_PER_MM = 0.001
S = MM_PER_PX * M_PER_MM          # meters per board-pixel
PCB_T = 1.6 * M_PER_MM            # 1.6 mm FR-4 thickness
Z_TOP = +0.5 * PCB_T
Z_BOT = -0.5 * PCB_T

CORRODED_TPS = {
    "TP2734", "TP2513", "TP2731", "TP2727", "TP2726",
    "TP2713", "TP2747", "TP2750", "TP2732", "TP2724"
}


class MeshBucket:
    """Accumulates triangles (positions, normals, optional UVs) for one material."""
    def __init__(self, has_uv=False):
        self.has_uv = has_uv
        self.pos = []
        self.norm = []
        self.uv = []
        self.idx = []
        self.vcount = 0

    def add_mesh(self, verts, norms, tris, uvs=None):
        n = len(verts)
        if n == 0 or len(tris) == 0:
            return
        self.pos.append(np.asarray(verts, dtype=np.float32))
        self.norm.append(np.asarray(norms, dtype=np.float32))
        if self.has_uv:
            self.uv.append(np.asarray(uvs, dtype=np.float32))
        self.idx.append(np.asarray(tris, dtype=np.uint32) + self.vcount)
        self.vcount += n

    def add_box(self, cx, cy, z0, z1, w, h, rot_deg=0.0):
        """Axis-aligned box rotated by -rot_deg around Z (matching SVG CW rot)."""
        if w <= 0 or h <= 0 or z1 <= z0:
            return
        hx, hy = 0.5 * w, 0.5 * h
        rad = math.radians(-rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def xform(lx, ly):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)

        def nrot(nx, ny):
            return (nx * ca - ny * sa, nx * sa + ny * ca, 0.0)

        p00 = xform(-hx, -hy)
        p10 = xform(+hx, -hy)
        p11 = xform(+hx, +hy)
        p01 = xform(-hx, +hy)

        verts = []
        norms = []
        tris = []

        def quad(a, b, c, d, n):
            base = len(verts)
            verts.extend([a, b, c, d])
            norms.extend([n, n, n, n])
            tris.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])

        # +Z top
        quad((p00[0], p00[1], z1), (p10[0], p10[1], z1), (p11[0], p11[1], z1), (p01[0], p01[1], z1), (0.0, 0.0, 1.0))
        # -Z bottom
        quad((p00[0], p00[1], z0), (p01[0], p01[1], z0), (p11[0], p11[1], z0), (p10[0], p10[1], z0), (0.0, 0.0, -1.0))
        # -Y front
        quad((p00[0], p00[1], z0), (p10[0], p10[1], z0), (p10[0], p10[1], z1), (p00[0], p00[1], z1), nrot(0.0, -1.0))
        # +X right
        quad((p10[0], p10[1], z0), (p11[0], p11[1], z0), (p11[0], p11[1], z1), (p10[0], p10[1], z1), nrot(1.0, 0.0))
        # +Y back
        quad((p11[0], p11[1], z0), (p01[0], p01[1], z0), (p01[0], p01[1], z1), (p11[0], p11[1], z1), nrot(0.0, 1.0))
        # -X left
        quad((p01[0], p01[1], z0), (p00[0], p00[1], z0), (p00[0], p00[1], z1), (p01[0], p01[1], z1), nrot(-1.0, 0.0))

        self.add_mesh(verts, norms, tris)

    def add_cylinder(self, cx, cy, z0, z1, radius, segs=20, inward=False, cap_top=True, cap_bot=True):
        if radius <= 0 or z1 <= z0:
            return
        angs = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
        cs = np.cos(angs)
        sn = np.sin(angs)
        verts = []
        norms = []
        tris = []

        # Side wall
        base = 0
        for i in range(segs):
            x = cx + radius * cs[i]
            y = cy + radius * sn[i]
            nx = -cs[i] if inward else cs[i]
            ny = -sn[i] if inward else sn[i]
            verts.append((x, y, z0))
            norms.append((nx, ny, 0.0))
            verts.append((x, y, z1))
            norms.append((nx, ny, 0.0))
        for i in range(segs):
            j = (i + 1) % segs
            b0, t0 = base + 2 * i, base + 2 * i + 1
            b1, t1 = base + 2 * j, base + 2 * j + 1
            if inward:
                tris.append([b0, t0, t1])
                tris.append([b0, t1, b1])
            else:
                tris.append([b0, b1, t1])
                tris.append([b0, t1, t0])

        if cap_top and not inward:
            c_idx = len(verts)
            verts.append((cx, cy, z1))
            norms.append((0.0, 0.0, 1.0))
            ring = len(verts)
            for i in range(segs):
                verts.append((cx + radius * cs[i], cy + radius * sn[i], z1))
                norms.append((0.0, 0.0, 1.0))
            for i in range(segs):
                j = (i + 1) % segs
                tris.append([c_idx, ring + i, ring + j])

        if cap_bot and not inward:
            c_idx = len(verts)
            verts.append((cx, cy, z0))
            norms.append((0.0, 0.0, -1.0))
            ring = len(verts)
            for i in range(segs):
                verts.append((cx + radius * cs[i], cy + radius * sn[i], z0))
                norms.append((0.0, 0.0, -1.0))
            for i in range(segs):
                j = (i + 1) % segs
                tris.append([c_idx, ring + j, ring + i])

        self.add_mesh(verts, norms, tris)

    def add_local_box(self, cx, cy, rot_deg, lx, ly, z0, z1, w, h):
        """Place a box at local offset (lx, ly) inside a component rotated by rot_deg (SVG CW)."""
        rad = math.radians(-rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        wx = cx + lx * ca - ly * sa
        wy = cy + lx * sa + ly * ca
        self.add_box(wx, wy, z0, z1, w, h, rot_deg)

    def add_local_cyl(self, cx, cy, rot_deg, lx, ly, z0, z1, r, segs=16):
        rad = math.radians(-rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        wx = cx + lx * ca - ly * sa
        wy = cy + lx * sa + ly * ca
        self.add_cylinder(wx, wy, z0, z1, r, segs=segs)

    def finalize(self):
        if self.vcount == 0:
            return None
        pos = np.vstack(self.pos).astype(np.float32)
        norm = np.vstack(self.norm).astype(np.float32)
        idx = np.vstack(self.idx).reshape(-1).astype(np.uint32)
        uv = np.vstack(self.uv).astype(np.float32) if self.has_uv else None
        return pos, norm, uv, idx


def build_pcb_geometry(board, W_px, H_px):
    """Build triangulated Top (+Z), Bottom (-Z), outer FR-4 rim, and 9 hole barrels."""
    outline_px = np.asarray(board["board"]["outline"], dtype=np.float64)
    holes = board["board"].get("holes", [])

    # Convert outline to 3D XY (meters)
    def px_to_xy(px, py):
        return ((px - 0.5 * W_px) * S, (0.5 * H_px - py) * S)

    # Ensure outer ring is CCW in 3D XY (signed area > 0)
    outer_xy = np.array([px_to_xy(p[0], p[1]) for p in outline_px], dtype=np.float64)
    signed_area = 0.5 * np.sum(outer_xy[:, 0] * np.roll(outer_xy[:, 1], -1) - np.roll(outer_xy[:, 0], -1) * outer_xy[:, 1])
    if signed_area < 0:
        outer_xy = outer_xy[::-1]
        outline_px = outline_px[::-1]

    rings_xy = [outer_xy]
    rings_px = [outline_px]
    hole_meta = []

    for h in holes:
        hx, hy, hr = float(h["x"]), float(h["y"]), float(h["r"])
        segs = 32 if hr >= 22 else 20
        # Hole ring must be CW in 3D XY for earcut
        angs = np.linspace(0.0, -2.0 * math.pi, segs, endpoint=False)
        h_px = np.column_stack([hx + hr * np.cos(angs), hy - hr * np.sin(angs)])
        h_xy = np.array([px_to_xy(p[0], p[1]) for p in h_px], dtype=np.float64)
        rings_xy.append(h_xy)
        rings_px.append(h_px)
        hole_meta.append((hx, hy, hr, h_xy, segs))

    all_xy = np.vstack(rings_xy)
    all_px = np.vstack(rings_px)
    ring_ends = np.cumsum([len(r) for r in rings_xy]).astype(np.uint32)

    tri_indices = earcut.triangulate_float64(all_xy, ring_ends).reshape(-1, 3)

    # Verify winding is +Z upward; if downward, flip
    v0 = all_xy[tri_indices[0, 0]]
    v1 = all_xy[tri_indices[0, 1]]
    v2 = all_xy[tri_indices[0, 2]]
    cross_z = (v1[0] - v0[0]) * (v2[1] - v0[1]) - (v1[1] - v0[1]) * (v2[0] - v0[0])
    if cross_z < 0:
        tri_indices = tri_indices[:, [0, 2, 1]]

    # 1. Top textured face (Z = +Z_TOP, normal +Z)
    top_bucket = MeshBucket(has_uv=True)
    n_v = len(all_xy)
    top_verts = np.column_stack([all_xy[:, 0], all_xy[:, 1], np.full(n_v, Z_TOP)])
    top_norms = np.tile([0.0, 0.0, 1.0], (n_v, 1))
    top_uvs = np.column_stack([all_px[:, 0] / W_px, all_px[:, 1] / H_px])
    top_bucket.add_mesh(top_verts, top_norms, tri_indices, top_uvs)

    # 2. Bottom textured face (Z = Z_BOT, normal -Z, reversed triangle winding)
    # Using bot_board_readable.jpg with v = 1.0 - py/H so bottom text reads right-side-up!
    bot_bucket = MeshBucket(has_uv=True)
    bot_verts = np.column_stack([all_xy[:, 0], all_xy[:, 1], np.full(n_v, Z_BOT)])
    bot_norms = np.tile([0.0, 0.0, -1.0], (n_v, 1))
    bot_uvs = np.column_stack([all_px[:, 0] / W_px, 1.0 - (all_px[:, 1] / H_px)])
    bot_bucket.add_mesh(bot_verts, bot_norms, tri_indices[:, [0, 2, 1]], bot_uvs)

    # 3. Outer FR-4 board edge + unplated hole barrels
    edge_bucket = MeshBucket(has_uv=False)
    plated_bucket = MeshBucket(has_uv=False)

    def add_wall(ring, outward=True, bucket=edge_bucket):
        m = len(ring)
        verts, norms, tris = [], [], []
        for i in range(m):
            j = (i + 1) % m
            x0, y0 = ring[i]
            x1, y1 = ring[j]
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy) or 1.0
            # For CCW ring, outward normal is (dy, -dx)/ln
            nx, ny = (dy / ln, -dx / ln) if outward else (-dy / ln, dx / ln)
            base = len(verts)
            verts.extend([(x0, y0, Z_BOT), (x1, y1, Z_BOT), (x1, y1, Z_TOP), (x0, y0, Z_TOP)])
            norms.extend([(nx, ny, 0.0)] * 4)
            if outward:
                tris.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])
            else:
                tris.extend([[base, base + 2, base + 1], [base, base + 3, base + 2]])
        bucket.add_mesh(verts, norms, tris)

    add_wall(outer_xy, outward=True, bucket=edge_bucket)

    # Hole walls: large cutouts (r > 35px) = raw FR-4 edge; mounting holes = plated HASL/gold barrel!
    for hx, hy, hr, h_xy, segs in hole_meta:
        cx, cy = px_to_xy(hx, hy)
        r_m = hr * S
        if hr > 32:
            edge_bucket.add_cylinder(cx, cy, Z_BOT, Z_TOP, r_m, segs=segs, inward=True, cap_top=False, cap_bot=False)
        else:
            plated_bucket.add_cylinder(cx, cy, Z_BOT, Z_TOP, r_m, segs=segs, inward=True, cap_top=False, cap_bot=False)

    return top_bucket, bot_bucket, edge_bucket, plated_bucket


def add_component_3d(c, W_px, H_px, buckets):
    """Add realistic multi-part 3D geometry for a single component into material buckets."""
    side = c.get("side", "top")
    cat = c.get("cat", "resistor")
    cid = c.get("id", "")
    dnp = bool(c.get("dnp", False))

    cx = (float(c["x"]) - 0.5 * W_px) * S
    cy = (0.5 * H_px - float(c["y"])) * S
    w = float(c.get("w", 10)) * S
    h = float(c.get("h", 10)) * S
    rot = float(c.get("rot", 0.0))

    # Direction & base Z
    is_bot = (side == "bottom")
    z_base = Z_BOT if is_bot else Z_TOP

    def z_span(h_mm, z_off_mm=0.0):
        """Return (z0, z1) with z0 < z1 protruding outward from the board face."""
        if is_bot:
            z1 = z_base - z_off_mm * M_PER_MM
            z0 = z1 - h_mm * M_PER_MM
            return z0, z1
        else:
            z0 = z_base + z_off_mm * M_PER_MM
            z1 = z0 + h_mm * M_PER_MM
            return z0, z1

    # --- DNP (Empty Pads) ---
    if dnp:
        z0, z1 = z_span(0.06)
        b_pad = buckets["dnp_pad"]
        if w >= h:
            pw = min(w * 0.30, 0.9 * M_PER_MM)
            b_pad.add_local_box(cx, cy, rot, -0.5 * (w - pw), 0.0, z0, z1, pw, h * 0.92)
            b_pad.add_local_box(cx, cy, rot, +0.5 * (w - pw), 0.0, z0, z1, pw, h * 0.92)
        else:
            ph = min(h * 0.30, 0.9 * M_PER_MM)
            b_pad.add_local_box(cx, cy, rot, 0.0, -0.5 * (h - ph), z0, z1, w * 0.92, ph)
            b_pad.add_local_box(cx, cy, rot, 0.0, +0.5 * (h - ph), z0, z1, w * 0.92, ph)
        return

    # Select layer prefix
    L = "bot_" if is_bot else "top_"

    # --- THROUGH-HOLE HEADERS (side == "both": J2001, J801) ---
    if side == "both":
        # Top black pin header shroud + gold pins sticking out top AND solder tails on bottom!
        b_blk = buckets["top_ic_black"]
        b_gold = buckets["top_gold"]
        b_silv = buckets["bot_silver"]
        b_blk.add_box(cx, cy, Z_TOP, Z_TOP + 2.4 * M_PER_MM, w * 0.94, h * 0.94, rot)
        # Pin grid
        long_x = (w >= h)
        p_raw = c.get("pin_count") or c.get("pins")
        npins = len(p_raw) if isinstance(p_raw, list) else int(p_raw or (10 if long_x else 5))
        rows = int(c.get("rows") or 2)
        cols = max(1, (npins + rows - 1) // rows)
        pw = 0.64 * M_PER_MM
        for r_i in range(rows):
            for c_i in range(cols):
                fx = ((c_i + 0.5) / cols - 0.5) * (w * 0.80) if long_x else ((r_i + 0.5) / rows - 0.5) * (w * 0.60)
                fy = ((r_i + 0.5) / rows - 0.5) * (h * 0.60) if long_x else ((c_i + 0.5) / cols - 0.5) * (h * 0.80)
                b_gold.add_local_box(cx, cy, rot, fx, fy, Z_TOP, Z_TOP + 5.8 * M_PER_MM, pw, pw)
                b_silv.add_local_box(cx, cy, rot, fx, fy, Z_BOT - 2.2 * M_PER_MM, Z_BOT, pw, pw)
                b_silv.add_local_cyl(cx, cy, rot, fx, fy, Z_BOT - 0.35 * M_PER_MM, Z_BOT, pw * 1.15, segs=10)
        return

    # --- BOTTOM TEST POINTS (293 pads) ---
    if cat == "testpoint":
        r_m = max(0.32 * M_PER_MM, 0.5 * min(w, h))
        z0, z1 = z_span(0.08)
        b_tp = buckets["bot_corroded"] if cid in CORRODED_TPS else buckets["bot_gold"]
        b_tp.add_cylinder(cx, cy, z0, z1, r_m, segs=14)
        return

    # --- RF SHIELD MODULES (U1000 SoC, U1601 Fn-Link) ---
    if cat == "module":
        # Thin dark-green sub-PCB carrier + brushed aluminum RF can + gold castellated edge pads!
        z0, z1 = z_span(0.8)
        buckets[L + "ferrite"].add_box(cx, cy, z0, z1, w, h, rot)
        can_h = 3.2 if cid == "U1000" else 2.6
        # U1601 Fn-Link has PCB antenna sticking out one end; shield covers ~72%
        if cid == "U1601":
            z0c, z1c = z_span(can_h, 0.8)
            buckets[L + "alu"].add_local_box(cx, cy, rot, 0.0, +0.12 * h, z0c, z1c, w * 0.90, h * 0.68)
            # PCB antenna tab in lighter green/gold trace look
            z0a, z1a = z_span(0.15, 0.8)
            buckets[L + "gold"].add_local_box(cx, cy, rot, 0.0, -0.34 * h, z0a, z1a, w * 0.72, h * 0.16)
        else:
            z0c, z1c = z_span(can_h, 0.8)
            buckets[L + "alu"].add_box(cx, cy, z0c, z1c, w * 0.94, h * 0.94, rot)
            # Subtle raised lid bevel
            z0l, z1l = z_span(0.25, 0.8 + can_h)
            buckets[L + "alu"].add_box(cx, cy, z0l, z1l, w * 0.88, h * 0.88, rot)
        # Castellated gold solder fillets along edges
        z0p, z1p = z_span(0.45)
        n_edge = 16 if cid == "U1000" else 8
        for i in range(n_edge):
            f = ((i + 0.5) / n_edge - 0.5) * 0.86
            pw = (w * 0.45) / n_edge
            buckets[L + "gold"].add_local_box(cx, cy, rot, f * w, -0.5 * h, z0p, z1p, pw, 0.9 * M_PER_MM)
            buckets[L + "gold"].add_local_box(cx, cy, rot, f * w, +0.5 * h, z0p, z1p, pw, 0.9 * M_PER_MM)
            buckets[L + "gold"].add_local_box(cx, cy, rot, -0.5 * w, f * h, z0p, z1p, 0.9 * M_PER_MM, pw)
            buckets[L + "gold"].add_local_box(cx, cy, rot, +0.5 * w, f * h, z0p, z1p, 0.9 * M_PER_MM, pw)
        return

    # --- ICs & CRYSTAL ---
    if cat == "ic":
        if cid.startswith("QZ"):
            # Metal quartz crystal (HC-49 / SMD 3225/5032 metal lid)
            z0, z1 = z_span(0.45)
            buckets[L + "ferrite"].add_box(cx, cy, z0, z1, w * 0.96, h * 0.96, rot)
            z0m, z1m = z_span(0.75, 0.45)
            buckets[L + "alu"].add_box(cx, cy, z0m, z1m, w * 0.88, h * 0.88, rot)
            return
        max_mm = max(w, h) / M_PER_MM
        body_h = 1.6 if max_mm > 10 else (1.2 if max_mm > 4.5 else 0.85)
        # Matte black epoxy body
        z0, z1 = z_span(body_h, 0.12)
        buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.84, h * 0.84, rot)
        # Pin 1 white dot
        z0d, z1d = z_span(0.08, 0.12 + body_h)
        buckets[L + "white_plastic"].add_local_cyl(cx, cy, rot, -0.30 * w, +0.30 * h, z0d, z1d, max(0.25 * M_PER_MM, min(w, h) * 0.05), segs=10)
        # Gull-wing leads around perimeter
        z0l, z1l = z_span(0.35)
        if max_mm > 10:  # LQFP-100 (U2001): 25 pins per side
            n_side = 25
            lw = (w * 0.42) / n_side
            for i in range(n_side):
                f = ((i + 0.5) / n_side - 0.5) * 0.78
                buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, -0.47 * h, z0l, z1l, lw, h * 0.10)
                buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, +0.47 * h, z0l, z1l, lw, h * 0.10)
                buckets[L + "silver"].add_local_box(cx, cy, rot, -0.47 * w, f * h, z0l, z1l, w * 0.10, lw)
                buckets[L + "silver"].add_local_box(cx, cy, rot, +0.47 * w, f * h, z0l, z1l, w * 0.10, lw)
        else:
            n_side = max(4, min(8, int(round(max_mm * 1.4))))
            if w >= h:
                lw = (w * 0.44) / n_side
                for i in range(n_side):
                    f = ((i + 0.5) / n_side - 0.5) * 0.78
                    buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, -0.47 * h, z0l, z1l, lw, h * 0.14)
                    buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, +0.47 * h, z0l, z1l, lw, h * 0.14)
            else:
                lh = (h * 0.44) / n_side
                for i in range(n_side):
                    f = ((i + 0.5) / n_side - 0.5) * 0.78
                    buckets[L + "silver"].add_local_box(cx, cy, rot, -0.47 * w, f * h, z0l, z1l, w * 0.14, lh)
                    buckets[L + "silver"].add_local_box(cx, cy, rot, +0.47 * w, f * h, z0l, z1l, w * 0.14, lh)
        return

    # --- CONNECTORS ---
    if cat == "connector":
        # Flat edge/spring test pad array (J2802)
        if cid == "J2802":
            z0, z1 = z_span(0.12)
            npins = 8
            pw = (w * 0.62) / npins
            for i in range(npins):
                f = ((i + 0.5) / npins - 0.5) * 0.88
                buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, 0.0, z0, z1, pw, h * 0.86)
            return

        # White/ivory shrouded JST / wire-to-board housing with recessed cavity & metal pins!
        long_x = (w >= h)
        long_mm = max(w, h) / M_PER_MM
        short_mm = min(w, h) / M_PER_MM
        wall_h = 6.0 if cid == "J_BATT" else (5.2 if short_mm > 5.0 else 4.2)
        wall_t = max(0.55 * M_PER_MM, min(w, h) * 0.16)

        # Base floor
        z0b, z1b = z_span(1.1)
        buckets[L + "ivory"].add_box(cx, cy, z0b, z1b, w, h, rot)
        # 4 outer shroud walls forming a real hollow connector cavity!
        z0w, z1w = z_span(wall_h - 1.1, 1.1)
        buckets[L + "ivory"].add_local_box(cx, cy, rot, 0.0, -0.5 * (h - wall_t), z0w, z1w, w, wall_t)
        buckets[L + "ivory"].add_local_box(cx, cy, rot, 0.0, +0.5 * (h - wall_t), z0w, z1w, w, wall_t)
        buckets[L + "ivory"].add_local_box(cx, cy, rot, -0.5 * (w - wall_t), 0.0, z0w, z1w, wall_t, h - 2 * wall_t)
        buckets[L + "ivory"].add_local_box(cx, cy, rot, +0.5 * (w - wall_t), 0.0, z0w, z1w, wall_t, h - 2 * wall_t)

        # Individual metal pin posts inside the cavity + solder leads outside
        p_raw = c.get("pin_count") or c.get("pins")
        npins = len(p_raw) if isinstance(p_raw, list) else int(p_raw or max(2, min(14, int(round(long_mm / 1.8)))))
        z0p, z1p = z_span(wall_h * 0.72, 1.0)
        z0f, z1f = z_span(0.35)
        pin_sz = 0.45 * M_PER_MM
        for i in range(npins):
            f = ((i + 0.5) / npins - 0.5) * 0.76
            if long_x:
                buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, 0.0, z0p, z1p, pin_sz, pin_sz)
                buckets[L + "silver"].add_local_box(cx, cy, rot, f * w, +0.52 * h, z0f, z1f, pin_sz * 1.1, 0.9 * M_PER_MM)
            else:
                buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, f * h, z0p, z1p, pin_sz, pin_sz)
                buckets[L + "silver"].add_local_box(cx, cy, rot, +0.52 * w, f * h, z0f, z1f, 0.9 * M_PER_MM, pin_sz * 1.1)
        return

    # --- SWITCHES & BUTTONS ---
    if cat == "switch":
        if is_bot:
            # Bottom bumper/wheel micro-switches (S2201, S2202, S2601, S2602): black body + white plunger
            z0, z1 = z_span(5.4)
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.92, h * 0.85, rot)
            z0p, z1p = z_span(2.2, 5.4)
            buckets[L + "ivory"].add_local_box(cx, cy, rot, 0.0, 0.0, z0p, z1p, w * 0.28, h * 0.36)
            # Silver mounting legs
            z0l, z1l = z_span(0.5)
            for fx in (-0.36, 0.0, +0.36):
                buckets[L + "silver"].add_local_box(cx, cy, rot, fx * w, -0.46 * h, z0l, z1l, 1.0 * M_PER_MM, 0.8 * M_PER_MM)
                buckets[L + "silver"].add_local_box(cx, cy, rot, fx * w, +0.46 * h, z0l, z1l, 1.0 * M_PER_MM, 0.8 * M_PER_MM)
        else:
            # Top SMD tactile switches (SW2801, SW2501): black base + silver stamped lid + black round button
            z0, z1 = z_span(1.4)
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.88, h * 0.88, rot)
            z0s, z1s = z_span(0.35, 1.4)
            buckets[L + "alu"].add_box(cx, cy, z0s, z1s, w * 0.84, h * 0.84, rot)
            z0b, z1b = z_span(1.2, 1.75)
            buckets[L + "ic_black"].add_cylinder(cx, cy, z0b, z1b, min(w, h) * 0.27, segs=18)
            z0l, z1l = z_span(0.30)
            for fx in (-0.48, +0.48):
                for fy in (-0.32, +0.32):
                    buckets[L + "silver"].add_local_box(cx, cy, rot, fx * w, fy * h, z0l, z1l, 0.8 * M_PER_MM, 1.0 * M_PER_MM)
        return

    # --- LEDs & IR SENSORS ---
    if cat == "led":
        if is_bot:
            # Bottom IR optical emitter/receiver (IR2603, Q2608): black housing + dark glossy IR lens dome
            z0, z1 = z_span(4.0)
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.90, h * 0.90, rot)
            z0d, z1d = z_span(1.2, 4.0)
            buckets[L + "led_lens"].add_cylinder(cx, cy, z0d, z1d, min(w, h) * 0.36, segs=16)
        else:
            # Top SMD RGB Status LEDs (D2801, D2802, D2803): white PLCC body + warm translucent lens
            z0, z1 = z_span(1.1)
            buckets[L + "white_plastic"].add_box(cx, cy, z0, z1, w * 0.92, h * 0.92, rot)
            z0d, z1d = z_span(0.35, 1.1)
            buckets[L + "led_lens"].add_cylinder(cx, cy, z0d, z1d, min(w, h) * 0.34, segs=16)
        return

    # --- INDUCTORS & FERRITE BEADS ---
    if cat == "inductor":
        max_mm = max(w, h) / M_PER_MM
        if max_mm >= 5.0:
            # Large shielded SMD power inductor (L2501, L2401, L1): dark ferrite cube with chamfered top
            z0, z1 = z_span(3.6, 0.15)
            buckets[L + "ferrite"].add_box(cx, cy, z0, z1, w * 0.96, h * 0.96, rot)
            z0t, z1t = z_span(0.25, 3.75)
            buckets[L + "ferrite"].add_box(cx, cy, z0t, z1t, w * 0.88, h * 0.88, rot)
            z0p, z1p = z_span(0.25)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.44 * w, 0.0, z0p, z1p, w * 0.16, h * 0.72)
            buckets[L + "silver"].add_local_box(cx, cy, rot, +0.44 * w, 0.0, z0p, z1p, w * 0.16, h * 0.72)
        else:
            # Small SMD ferrite bead / chip inductor
            bh = 0.85 if max_mm > 2.2 else 0.55
            z0, z1 = z_span(bh)
            if w >= h:
                buckets[L + "ferrite"].add_box(cx, cy, z0, z1, w * 0.68, h * 0.92, rot)
                buckets[L + "silver"].add_local_box(cx, cy, rot, -0.41 * w, 0.0, z0, z1, w * 0.20, h * 0.96)
                buckets[L + "silver"].add_local_box(cx, cy, rot, +0.41 * w, 0.0, z0, z1, w * 0.20, h * 0.96)
            else:
                buckets[L + "ferrite"].add_box(cx, cy, z0, z1, w * 0.92, h * 0.68, rot)
                buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, -0.41 * h, z0, z1, w * 0.96, h * 0.20)
                buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, +0.41 * h, z0, z1, w * 0.96, h * 0.20)
        return

    # --- CAPACITORS (Electrolytic Aluminum Cans vs Tan MLCC Ceramic!) ---
    if cat == "capacitor":
        min_mm = min(w, h) / M_PER_MM
        max_mm = max(w, h) / M_PER_MM
        # Square/round large capacitors >= 4.2mm on BOTH axes -> SMD Aluminum Electrolytic Can!
        if min_mm >= 4.2 and max_mm >= 4.2:
            can_r = 0.45 * min(w, h)
            can_h = 5.4 if min_mm >= 6.0 else 4.5
            # Black plastic base plate
            z0b, z1b = z_span(0.75)
            buckets[L + "ic_black"].add_box(cx, cy, z0b, z1b, w * 0.96, h * 0.96, rot)
            # Shiny brushed aluminum can cylinder
            z0c, z1c = z_span(can_h, 0.75)
            buckets[L + "alu"].add_cylinder(cx, cy, z0c, z1c, can_r, segs=24)
            # Dark-blue/black cathode polarity band on one side of top cap
            z0m, z1m = z_span(0.10, 0.75 + can_h)
            buckets[L + "cap_stripe"].add_local_box(cx, cy, rot, -0.45 * can_r, 0.0, z0m, z1m, can_r * 0.65, can_r * 1.40)
            # Silver bottom tabs
            z0t, z1t = z_span(0.25)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.48 * w, 0.0, z0t, z1t, w * 0.14, h * 0.28)
            buckets[L + "silver"].add_local_box(cx, cy, rot, +0.48 * w, 0.0, z0t, z1t, w * 0.14, h * 0.28)
            return

        # Ceramic MLCC capacitor: warm tan body + shiny silver end terminations!
        bh = 1.15 if max_mm > 3.2 else (0.85 if max_mm > 2.2 else 0.55)
        z0, z1 = z_span(bh)
        if w >= h:
            buckets[L + "cap_tan"].add_box(cx, cy, z0, z1, w * 0.66, h * 0.92, rot)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.40 * w, 0.0, z0, z1, w * 0.22, h * 0.98)
            buckets[L + "silver"].add_local_box(cx, cy, rot, +0.40 * w, 0.0, z0, z1, w * 0.22, h * 0.98)
        else:
            buckets[L + "cap_tan"].add_box(cx, cy, z0, z1, w * 0.92, h * 0.66, rot)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, -0.40 * h, z0, z1, w * 0.98, h * 0.22)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, +0.40 * h, z0, z1, w * 0.98, h * 0.22)
        return

    # --- RESISTORS (Matte Black Body + Silver End Caps!) ---
    if cat == "resistor":
        max_mm = max(w, h) / M_PER_MM
        bh = 0.72 if max_mm > 3.2 else (0.58 if max_mm > 2.2 else 0.44)
        z0, z1 = z_span(bh)
        if w >= h:
            buckets[L + "res_black"].add_box(cx, cy, z0, z1, w * 0.68, h * 0.92, rot)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.41 * w, 0.0, z0, z1, w * 0.20, h * 0.96)
            buckets[L + "silver"].add_local_box(cx, cy, rot, +0.41 * w, 0.0, z0, z1, w * 0.20, h * 0.96)
        else:
            buckets[L + "res_black"].add_box(cx, cy, z0, z1, w * 0.92, h * 0.68, rot)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, -0.41 * h, z0, z1, w * 0.96, h * 0.20)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, +0.41 * h, z0, z1, w * 0.96, h * 0.20)
        return

    # --- TRANSISTORS (DPAK, SOT-89, SOT-23) ---
    if cat == "transistor":
        max_mm = max(w, h) / M_PER_MM
        bh = 2.2 if max_mm >= 5.5 else (1.45 if max_mm >= 3.8 else 0.95)
        z0, z1 = z_span(bh, 0.08)
        z0l, z1l = z_span(0.32)
        if w >= h:
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.72, h * 0.80, rot)
            # Collector tab on one side + 3 legs on other
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, +0.44 * h, z0l, z1l, w * 0.44, h * 0.22)
            for fx in (-0.30, 0.0, +0.30):
                buckets[L + "silver"].add_local_box(cx, cy, rot, fx * w, -0.44 * h, z0l, z1l, w * 0.14, h * 0.22)
        else:
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.80, h * 0.72, rot)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.44 * w, 0.0, z0l, z1l, w * 0.22, h * 0.44)
            for fy in (-0.30, 0.0, +0.30):
                buckets[L + "silver"].add_local_box(cx, cy, rot, +0.44 * w, fy * h, z0l, z1l, w * 0.22, h * 0.14)
        return

    # --- DIODES & ESD ---
    if cat == "diode":
        max_mm = max(w, h) / M_PER_MM
        bh = 2.1 if max_mm >= 5.5 else (1.5 if max_mm >= 3.8 else 0.75)
        z0, z1 = z_span(bh, 0.08)
        z0l, z1l = z_span(0.35)
        z0b, z1b = z_span(0.06, 0.08 + bh)
        if w >= h:
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.74, h * 0.88, rot)
            buckets[L + "alu"].add_local_box(cx, cy, rot, -0.24 * w, 0.0, z0b, z1b, w * 0.10, h * 0.86)
            buckets[L + "silver"].add_local_box(cx, cy, rot, -0.44 * w, 0.0, z0l, z1l, w * 0.16, h * 0.56)
            buckets[L + "silver"].add_local_box(cx, cy, rot, +0.44 * w, 0.0, z0l, z1l, w * 0.16, h * 0.56)
        else:
            buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w * 0.88, h * 0.74, rot)
            buckets[L + "alu"].add_local_box(cx, cy, rot, 0.0, -0.24 * h, z0b, z1b, w * 0.86, h * 0.10)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, -0.44 * h, z0l, z1l, w * 0.56, h * 0.16)
            buckets[L + "silver"].add_local_box(cx, cy, rot, 0.0, +0.44 * h, z0l, z1l, w * 0.56, h * 0.16)
        return

    # Fallback generic SMD
    z0, z1 = z_span(0.8)
    buckets[L + "ic_black"].add_box(cx, cy, z0, z1, w, h, rot)


def encode_jpeg_bytes(path, quality=90):
    img = Image.open(path).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def write_glb(out_path, mesh_specs, materials, images_bytes):
    """Assemble a clean, spec-compliant binary glTF 2.0 (.glb) with Adom Babylon 9.5 layers & tooltips."""
    bin_chunks = []
    bin_len = 0
    buffer_views = []
    accessors = []
    textures = []
    images = []

    def append_bytes(raw, target=None):
        nonlocal bin_len
        pad = (4 - (bin_len % 4)) % 4
        if pad:
            bin_chunks.append(b"\x00" * pad)
            bin_len += pad
        offset = bin_len
        bin_chunks.append(raw)
        bin_len += len(raw)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        return idx

    # Embed JPEG textures
    samplers = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}]
    for img_bytes, mime in images_bytes:
        bv_idx = append_bytes(img_bytes)
        img_idx = len(images)
        images.append({"bufferView": bv_idx, "mimeType": mime})
        textures.append({"sampler": 0, "source": img_idx})

    meshes = []
    nodes = []
    layer_groups = {}  # layer_key -> (node_idx, children_list)

    for spec in mesh_specs:
        finalized = spec["bucket"].finalize()
        if finalized is None:
            continue
        pos, norm, uv, idx_arr = finalized

        # Positions (VEC3 FLOAT)
        bv_pos = append_bytes(pos.tobytes(), target=34962)
        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos, "componentType": 5126, "count": len(pos), "type": "VEC3",
            "min": [float(x) for x in pos.min(axis=0)],
            "max": [float(x) for x in pos.max(axis=0)],
        })

        # Normals (VEC3 FLOAT)
        bv_norm = append_bytes(norm.tobytes(), target=34962)
        acc_norm = len(accessors)
        accessors.append({
            "bufferView": bv_norm, "componentType": 5126, "count": len(norm), "type": "VEC3",
        })

        attrs = {"POSITION": acc_pos, "NORMAL": acc_norm}
        if uv is not None:
            bv_uv = append_bytes(uv.tobytes(), target=34962)
            acc_uv = len(accessors)
            accessors.append({
                "bufferView": bv_uv, "componentType": 5126, "count": len(uv), "type": "VEC2",
            })
            attrs["TEXCOORD_0"] = acc_uv

        # Indices (SCALAR UNSIGNED_INT)
        bv_idx = append_bytes(idx_arr.tobytes(), target=34963)
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx, "componentType": 5125, "count": len(idx_arr), "type": "SCALAR",
        })

        mesh_idx = len(meshes)
        meshes.append({
            "name": spec["name"],
            "primitives": [{
                "attributes": attrs,
                "indices": acc_idx,
                "material": spec["mat_idx"],
            }]
        })

        # Ensure parent layer group node exists (for Babylon 9.5 Layers toolbar!)
        lkey = spec["layer_key"]
        if lkey not in layer_groups:
            g_idx = len(nodes)
            nodes.append({
                "name": spec["layer_label"],
                "children": [],
                "extras": {
                    "adomLayer": {
                        "key": lkey,
                        "label": spec["layer_label"],
                        "group": "Board",
                        "hidden": False,
                    }
                }
            })
            layer_groups[lkey] = g_idx

        n_idx = len(nodes)
        node_obj = {"name": spec["name"], "mesh": mesh_idx}
        if spec.get("tooltip"):
            node_obj["extras"] = {"tooltip": spec["tooltip"]}
        nodes.append(node_obj)
        nodes[layer_groups[lkey]]["children"].append(n_idx)

    # Pad binary buffer to 4-byte boundary
    pad = (4 - (bin_len % 4)) % 4
    if pad:
        bin_chunks.append(b"\x00" * pad)
        bin_len += pad
    bin_blob = b"".join(bin_chunks)

    root_nodes = list(layer_groups.values())
    gltf = {
        "asset": {"version": "2.0", "generator": "Shark UR2360EE 3D Board Builder"},
        "scene": 0,
        "scenes": [{"name": "Shark_UR2360EE", "nodes": root_nodes}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "textures": textures,
        "images": images,
        "samplers": samplers,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": bin_len}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    jpad = (4 - (len(json_bytes) % 4)) % 4
    if jpad:
        json_bytes += b" " * jpad

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    json_hdr = struct.pack("<I4s", len(json_bytes), b"JSON")
    bin_hdr = struct.pack("<I4s", len(bin_blob), b"BIN\x00")

    tmp = out_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(header)
        f.write(json_hdr)
        f.write(json_bytes)
        f.write(bin_hdr)
        f.write(bin_blob)
    os.replace(tmp, out_path)
    return total_len, len(meshes), sum(a["count"] for a in accessors if a["type"] == "VEC3") // 2


def build():
    board = json.load(open(DATA_FILE, "r", encoding="utf-8"))
    W_px = float(board["board"].get("width", 2020))
    H_px = float(board["board"].get("height", 950))

    top_path = TOP_IMG_PATH if os.path.exists(TOP_IMG_PATH) else TOP_IMG_FALLBACK
    top_jpg = encode_jpeg_bytes(top_path, quality=92)
    bot_jpg = encode_jpeg_bytes(BOT_IMG_PATH, quality=92)

    # 1. PCB Substrate
    pcb_top, pcb_bot, pcb_edge, pcb_plated = build_pcb_geometry(board, W_px, H_px)

    # 2. Material Buckets (split by layer: Top Parts, Bottom Parts, DNP Pads)
    bucket_keys = [
        "top_ic_black", "top_res_black", "top_cap_tan", "top_alu", "top_silver",
        "top_gold", "top_ivory", "top_white_plastic", "top_ferrite", "top_cap_stripe", "top_led_lens",
        "bot_ic_black", "bot_res_black", "bot_cap_tan", "bot_alu", "bot_silver",
        "bot_gold", "bot_corroded", "bot_ivory", "bot_white_plastic", "bot_ferrite", "bot_cap_stripe", "bot_led_lens",
        "dnp_pad",
    ]
    buckets = {k: MeshBucket(has_uv=False) for k in bucket_keys}

    for c in board["components"]:
        add_component_3d(c, W_px, H_px, buckets)

    # 3. PBR Materials
    materials = [
        # 0: PCB Top Photo
        {"name": "PCB_Top_Photo", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.05, "roughnessFactor": 0.42}},
        # 1: PCB Bottom Photo
        {"name": "PCB_Bottom_Photo", "pbrMetallicRoughness": {"baseColorTexture": {"index": 1}, "metallicFactor": 0.05, "roughnessFactor": 0.42}},
        # 2: FR-4 Green Edge
        {"name": "FR4_Edge", "pbrMetallicRoughness": {"baseColorFactor": [0.16, 0.28, 0.18, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.78}},
        # 3: Matte Black IC / Epoxy
        {"name": "IC_Epoxy_Black", "pbrMetallicRoughness": {"baseColorFactor": [0.09, 0.095, 0.105, 1.0], "metallicFactor": 0.05, "roughnessFactor": 0.46}},
        # 4: Matte Black Resistor
        {"name": "Resistor_Black", "pbrMetallicRoughness": {"baseColorFactor": [0.06, 0.065, 0.075, 1.0], "metallicFactor": 0.02, "roughnessFactor": 0.35}},
        # 5: Warm Tan Ceramic MLCC Capacitor
        {"name": "Capacitor_Tan", "pbrMetallicRoughness": {"baseColorFactor": [0.64, 0.48, 0.31, 1.0], "metallicFactor": 0.05, "roughnessFactor": 0.36}},
        # 6: Brushed Aluminum Can / RF Shield
        {"name": "Brushed_Aluminum", "pbrMetallicRoughness": {"baseColorFactor": [0.82, 0.84, 0.87, 1.0], "metallicFactor": 0.90, "roughnessFactor": 0.24}},
        # 7: Tin-Silver Solder / Leads
        {"name": "Tin_Silver_Lead", "pbrMetallicRoughness": {"baseColorFactor": [0.80, 0.82, 0.85, 1.0], "metallicFactor": 0.88, "roughnessFactor": 0.26}},
        # 8: ENIG Gold Pads / Pins
        {"name": "ENIG_Gold", "pbrMetallicRoughness": {"baseColorFactor": [0.88, 0.72, 0.28, 1.0], "metallicFactor": 0.90, "roughnessFactor": 0.25}},
        # 9: Corroded Pad (Left 27xx Fault Zone)
        {"name": "Corroded_Oxide_Pad", "pbrMetallicRoughness": {"baseColorFactor": [0.46, 0.42, 0.24, 1.0], "metallicFactor": 0.35, "roughnessFactor": 0.72}},
        # 10: Ivory JST Connector Nylon
        {"name": "JST_Ivory_Nylon", "pbrMetallicRoughness": {"baseColorFactor": [0.88, 0.84, 0.75, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.52}},
        # 11: Bright White Plastic (LEDs / Dots)
        {"name": "White_PLCC", "pbrMetallicRoughness": {"baseColorFactor": [0.92, 0.92, 0.90, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.40}},
        # 12: Dark Matte Ferrite Inductor
        {"name": "Ferrite_Core", "pbrMetallicRoughness": {"baseColorFactor": [0.18, 0.19, 0.21, 1.0], "metallicFactor": 0.18, "roughnessFactor": 0.62}},
        # 13: Electrolytic Cap Polarity Stripe (Navy/Black)
        {"name": "Cap_Cathode_Stripe", "pbrMetallicRoughness": {"baseColorFactor": [0.06, 0.08, 0.14, 1.0], "metallicFactor": 0.1, "roughnessFactor": 0.35}},
        # 14: Glossy LED / IR Optical Lens
        {"name": "LED_Lens", "pbrMetallicRoughness": {"baseColorFactor": [0.78, 0.84, 0.92, 1.0], "metallicFactor": 0.05, "roughnessFactor": 0.12}},
    ]

    mat_map = {
        "ic_black": 3, "res_black": 4, "cap_tan": 5, "alu": 6, "silver": 7,
        "gold": 8, "corroded": 9, "ivory": 10, "white_plastic": 11,
        "ferrite": 12, "cap_stripe": 13, "led_lens": 14,
    }

    mesh_specs = [
        {"name": "PCB_Top_Surface", "bucket": pcb_top, "mat_idx": 0, "layer_key": "pcb", "layer_label": "PCB Board",
         "tooltip": "Shark UR2360EE Mainboard — Top Surface (FR-4 1.6mm)"},
        {"name": "PCB_Bottom_Surface", "bucket": pcb_bot, "mat_idx": 1, "layer_key": "pcb", "layer_label": "PCB Board",
         "tooltip": "Shark UR2360EE Mainboard — Bottom Surface (293 Test Pads + Switches)"},
        {"name": "PCB_Edge_FR4", "bucket": pcb_edge, "mat_idx": 2, "layer_key": "pcb", "layer_label": "PCB Board"},
        {"name": "PCB_Mounting_Holes", "bucket": pcb_plated, "mat_idx": 7, "layer_key": "pcb", "layer_label": "PCB Board"},
    ]

    for suffix, m_idx in mat_map.items():
        if f"top_{suffix}" in buckets:
            mesh_specs.append({
                "name": f"Top_{suffix}",
                "bucket": buckets[f"top_{suffix}"],
                "mat_idx": m_idx,
                "layer_key": "top_parts",
                "layer_label": "Top Components",
                "tooltip": f"Top Components ({suffix.replace('_', ' ')})"
            })
        if f"bot_{suffix}" in buckets:
            tip = "Corroded 27xx Test Pads (Left IR Fault Zone)" if suffix == "corroded" else f"Bottom Components ({suffix.replace('_', ' ')})"
            mesh_specs.append({
                "name": f"Bottom_{suffix}",
                "bucket": buckets[f"bot_{suffix}"],
                "mat_idx": m_idx,
                "layer_key": "bottom_parts",
                "layer_label": "Bottom Components",
                "tooltip": tip,
            })

    mesh_specs.append({
        "name": "DNP_Empty_Pads",
        "bucket": buckets["dnp_pad"],
        "mat_idx": 8,
        "layer_key": "dnp_pads",
        "layer_label": "Empty / DNP Pads",
        "tooltip": "Unpopulated (DNP) Component Pads",
    })

    total_bytes, n_meshes, n_verts = write_glb(
        OUT_GLB,
        mesh_specs,
        materials,
        [(top_jpg, "image/jpeg"), (bot_jpg, "image/jpeg")]
    )
    print(f"OK: Built {OUT_GLB} ({total_bytes/1024:.1f} KB, {n_meshes} meshes, {n_verts:,} vertices, {len(board['components'])} components)")


if __name__ == "__main__":
    build()
