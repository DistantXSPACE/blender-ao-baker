"""UV layer handling for bakes.

Strategy:
    1. If a layer named UVMap_Bake exists, use it.
    2. Otherwise if the mesh has 2+ UV layers, use the second one.
    3. Otherwise create a new UVMap_Bake by copying the active UV layer.

Cycles bakes to whichever UV layer has `active_render` set, so we flip that
flag (and remember the previous one so we can restore it).
"""

from dataclasses import dataclass, field
from typing import List


class UVValidationError(Exception):
    """Raised when a mesh's UVs are unsafe to bake to."""


BAKE_UV_NAME = "UVMap_Bake"


@dataclass
class UVValidationResult:
    ok: bool
    degenerate_faces: int = 0
    out_of_bounds_faces: int = 0
    messages: List[str] = field(default_factory=list)


def _polygon_uv_area(uv_coords):
    """Shoelace area for an N-gon given a sequence of (u, v) tuples."""
    n = len(uv_coords)
    if n < 3:
        return 0.0
    area = 0.0
    for i in range(n):
        u1, v1 = uv_coords[i]
        u2, v2 = uv_coords[(i + 1) % n]
        area += u1 * v2 - u2 * v1
    return abs(area) * 0.5


def validate_bake_uv(obj, uv_layer_name=None, epsilon=1e-8):
    """Check the named (or active) UV layer for problems that would silently
    corrupt a bake.

    Hard failures (result.ok = False):
      - No UV layers at all
      - Named layer not found
      - One or more faces with zero-area UVs (would bake as black patches)

    Soft warnings (result.ok stays True):
      - Faces with UVs outside the 0-1 range (legitimate for UDIM/tiled,
        but usually means a forgotten unwrap)
    """
    result = UVValidationResult(ok=True)
    mesh = obj.data

    if not mesh.uv_layers:
        result.ok = False
        result.messages.append(f"{obj.name}: no UV layers on mesh")
        return result

    if uv_layer_name:
        uv_layer = mesh.uv_layers.get(uv_layer_name)
    else:
        uv_layer = mesh.uv_layers.active

    if uv_layer is None:
        result.ok = False
        result.messages.append(
            f"{obj.name}: bake UV layer '{uv_layer_name}' not found"
        )
        return result

    uv_data = uv_layer.data

    for poly in mesh.polygons:
        coords = [tuple(uv_data[li].uv) for li in poly.loop_indices]

        if _polygon_uv_area(coords) < epsilon:
            result.degenerate_faces += 1

        if any(u < 0.0 or u > 1.0 or v < 0.0 or v > 1.0 for u, v in coords):
            result.out_of_bounds_faces += 1

    if result.degenerate_faces > 0:
        result.ok = False
        result.messages.append(
            f"{obj.name}: {result.degenerate_faces} face(s) have zero-area "
            f"UVs on layer '{uv_layer.name}' — these would bake as black patches"
        )

    if result.out_of_bounds_faces > 0:
        result.messages.append(
            f"{obj.name}: {result.out_of_bounds_faces} face(s) have UVs "
            f"outside 0-1 (fine for UDIM/tiled, otherwise probably a mistake)"
        )

    return result


def ensure_bake_uv(obj):
    """Return the name of the UV layer to use for baking, creating it if needed.

    Raises ValueError if obj isn't a mesh or has no UV layers to copy from.
    """
    if obj.type != 'MESH':
        raise ValueError(f"{obj.name!r} is not a mesh")

    uv_layers = obj.data.uv_layers

    if not uv_layers:
        raise ValueError(
            f"{obj.name!r} has no UV layers — unwrap it before baking"
        )

    if BAKE_UV_NAME in uv_layers:
        return BAKE_UV_NAME

    if len(uv_layers) >= 2:
        return uv_layers[1].name

    # Only one UV layer — copy it to a new bake UV.
    new_layer = uv_layers.new(name=BAKE_UV_NAME, do_init=True)
    return new_layer.name


def set_active_uv_for_bake(obj, uv_name):
    """Activate the given UV layer for rendering. Returns the previous active-render
    UV name so it can be restored afterwards (or None if none was set)."""
    uv_layers = obj.data.uv_layers
    if uv_name not in uv_layers:
        raise ValueError(f"UV layer {uv_name!r} not found on {obj.name!r}")

    previous = None
    for layer in uv_layers:
        if layer.active_render:
            previous = layer.name
            break

    uv_layers[uv_name].active_render = True
    uv_layers.active = uv_layers[uv_name]
    return previous


def restore_active_uv(obj, uv_name):
    """Reset the active-render UV layer. No-op if uv_name is None or missing."""
    if not uv_name:
        return
    uv_layers = obj.data.uv_layers
    if uv_name in uv_layers:
        uv_layers[uv_name].active_render = True
        uv_layers.active = uv_layers[uv_name]