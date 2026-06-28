"""Temporary material setup for baking.

Cycles bakes the result into the active image-texture node of the active
material. Beyond that, what the bake *reads* differs per map type:

  - AO bakes a dedicated AO pass, so the existing surface shader is irrelevant;
    we only need an image-texture target node (`setup_bake_target`).
  - Curvature has no dedicated pass — we drive the surface with an Emission node
    fed by the Geometry node's Pointiness output and bake type='EMIT'
    (`setup_curvature_target`). That means temporarily re-routing each material's
    Material Output surface, which we record and restore on teardown.

Both paths share the "make sure every slot has a material" plumbing and the
image-texture target node. The teardown functions are intentionally defensive:
they must fully undo setup even if the bake failed halfway or threw.
"""

import bpy


TEMP_NODE_TAG = "_ao_baker_temp_node"
TEMP_MAT_PREFIX = "AOBaker_TempMaterial"


# --- Shared slot + target-node plumbing --------------------------------------

def _new_state():
    return {
        'original_material_count': 0,
        'filled_empty_slots': [],       # indices of slots that were None
        'added_nodes': [],              # (material, node) pairs to remove
        'original_active_nodes': {},    # material_name -> previous active node name
        'surface_links': {},            # material_name -> restore info (EMIT maps)
    }


def _ensure_material_slots(obj, state):
    """Make sure every material slot has a material so the bake can resolve nodes.

    Fills empty slots (and appends one slot if the object had none) with temp
    node-based materials, recording enough in `state` to undo it later.
    """
    state['original_material_count'] = len(obj.data.materials)

    # Object has zero material slots — append a temp one.
    if not obj.data.materials:
        temp_mat = bpy.data.materials.new(name=TEMP_MAT_PREFIX)
        temp_mat.use_nodes = True
        obj.data.materials.append(temp_mat)

    # Any empty slot needs a temp material so the bake can resolve nodes.
    for i, slot in enumerate(obj.material_slots):
        if slot.material is None:
            temp_mat = bpy.data.materials.new(name=f"{TEMP_MAT_PREFIX}_slot{i}")
            temp_mat.use_nodes = True
            slot.material = temp_mat
            state['filled_empty_slots'].append(i)


def _restore_material_slots(obj, state):
    """Undo `_ensure_material_slots` — clear temp slots and delete temp materials."""
    temp_materials = []
    for slot_index in state.get('filled_empty_slots', []):
        if slot_index < len(obj.material_slots):
            slot = obj.material_slots[slot_index]
            if slot.material and slot.material.name.startswith(TEMP_MAT_PREFIX):
                temp_materials.append(slot.material)
                slot.material = None

    # Pop any extra material slots we appended (object originally had none).
    while len(obj.data.materials) > state['original_material_count']:
        extra = obj.data.materials[len(obj.data.materials) - 1]
        if extra and extra.name.startswith(TEMP_MAT_PREFIX):
            temp_materials.append(extra)
        obj.data.materials.pop(index=len(obj.data.materials) - 1)

    # Delete the temp materials themselves from the blend file.
    for mat in temp_materials:
        try:
            bpy.data.materials.remove(mat, do_unlink=True)
        except (ReferenceError, RuntimeError):
            pass


def _unique_materials(obj):
    """Yield each distinct, non-None material on the object exactly once."""
    seen = set()
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None or mat.name in seen:
            continue
        seen.add(mat.name)
        if not mat.use_nodes:
            mat.use_nodes = True
        yield mat


def _add_target_node(mat, image, state):
    """Add the bake-target image-texture node to `mat` and make it active.

    Cycles bakes into the active image-texture node regardless of map type, so
    this is shared between AO and curvature.
    """
    nodes = mat.node_tree.nodes

    # Remember the previous active node so we can restore focus afterwards.
    state['original_active_nodes'][mat.name] = (
        nodes.active.name if nodes.active else None
    )

    tex_node = nodes.new(type='ShaderNodeTexImage')
    tex_node.image = image
    tex_node.label = "Bake Target"
    tex_node[TEMP_NODE_TAG] = True
    # Tuck it well below the main graph so it doesn't visually clutter.
    tex_node.location = (-600, -600)

    # This is the magic line — Cycles bakes into the active image-texture node.
    nodes.active = tex_node

    state['added_nodes'].append((mat, tex_node))
    return tex_node


def _remove_added_nodes(state):
    for mat, node in state.get('added_nodes', []):
        if not mat or not mat.node_tree:
            continue
        try:
            mat.node_tree.nodes.remove(node)
        except (ReferenceError, RuntimeError):
            pass  # node already gone — fine


def _restore_active_nodes(state):
    for mat_name, prev_name in state.get('original_active_nodes', {}).items():
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.use_nodes or not prev_name:
            continue
        prev_node = mat.node_tree.nodes.get(prev_name)
        if prev_node:
            mat.node_tree.nodes.active = prev_node


# --- AO bake target (dedicated AO pass — surface shader untouched) -----------

def setup_bake_target(obj, image):
    """Prepare obj so Cycles will bake AO into `image`.

    Returns an opaque state dict that must be passed back to
    teardown_bake_target(). Always pair calls in a try/finally.
    """
    state = _new_state()
    _ensure_material_slots(obj, state)
    for mat in _unique_materials(obj):
        _add_target_node(mat, image, state)
    return state


def teardown_bake_target(obj, state):
    """Undo everything setup_bake_target() did. Safe to call after partial failure."""
    if state is None:
        return
    _remove_added_nodes(state)
    _restore_active_nodes(state)
    _restore_material_slots(obj, state)


# --- Curvature bake target (Pointiness -> ColorRamp -> Emission, EMIT pass) ---

# ColorRamp positions that stretch Pointiness (which clusters around 0.5) into a
# usable curvature map: convex edges toward white, concave cavities toward black,
# flat surfaces mid-grey.
_CURVATURE_RAMP_LOW = 0.4
_CURVATURE_RAMP_HIGH = 0.6

# Default contrast (0..1) whose ramp band matches _CURVATURE_RAMP_LOW/HIGH:
# spread = 0.5 * (1 - contrast) = 0.1  ->  stops at 0.4 / 0.6.
_CURVATURE_DEFAULT_CONTRAST = 0.8


def _contrast_to_ramp(contrast):
    """Map a 0..1 contrast value to symmetric ColorRamp stop positions.

    Higher contrast narrows the band around 0.5 (more punch); lower contrast
    widens it toward a full 0..1 gradient (softer). A small floor keeps the two
    stops from collapsing onto the same position.
    """
    if contrast is None:
        contrast = _CURVATURE_DEFAULT_CONTRAST
    contrast = max(0.0, min(1.0, float(contrast)))
    spread = max(0.001, 0.5 * (1.0 - contrast))
    low = max(0.0, 0.5 - spread)
    high = min(1.0, 0.5 + spread)
    return low, high


def _find_or_create_output(node_tree):
    """Return the material's active Output node, creating one if absent.

    Returns (output_node, created) where `created` is True if we had to add it.
    """
    fallback = None
    for n in node_tree.nodes:
        if n.type == 'OUTPUT_MATERIAL':
            if getattr(n, 'is_active_output', False):
                return n, False
            if fallback is None:
                fallback = n
    if fallback is not None:
        return fallback, False
    return node_tree.nodes.new(type='ShaderNodeOutputMaterial'), True


def _surface_input(output_node):
    return output_node.inputs.get("Surface") or output_node.inputs[0]


def setup_curvature_target(obj, image, contrast=None):
    """Prepare obj so a type='EMIT' bake into `image` yields a curvature map.

    Per material: record and replace the Material Output's Surface link with an
    Emission shader driven by Geometry.Pointiness through a contrast ColorRamp,
    then add the image-texture bake target. Restore with
    teardown_curvature_target() — always pair in try/finally.
    """
    state = _new_state()
    _ensure_material_slots(obj, state)

    ramp_low, ramp_high = _contrast_to_ramp(contrast)

    for mat in _unique_materials(obj):
        node_tree = mat.node_tree
        nodes = node_tree.nodes

        output_node, created_output = _find_or_create_output(node_tree)
        surface = _surface_input(output_node)

        # Record the existing surface link so we can put it back verbatim.
        original_from = None
        for link in node_tree.links:
            if link.to_node == output_node and link.to_socket == surface:
                original_from = (link.from_node.name, link.from_socket.name)
                break

        state['surface_links'][mat.name] = {
            'output_node': output_node.name,
            'from': original_from,
            'created_output': created_output,
        }

        # Build the curvature signal graph.
        geo = nodes.new(type='ShaderNodeNewGeometry')
        geo.location = (-900, 200)
        ramp = nodes.new(type='ShaderNodeValToRGB')
        ramp.location = (-700, 200)
        ramp.color_ramp.elements[0].position = ramp_low
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = ramp_high
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        emit = nodes.new(type='ShaderNodeEmission')
        emit.location = (-450, 200)

        for n in (geo, ramp, emit):
            n[TEMP_NODE_TAG] = True
            state['added_nodes'].append((mat, n))

        node_tree.links.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
        node_tree.links.new(ramp.outputs["Color"], emit.inputs["Color"])
        node_tree.links.new(emit.outputs["Emission"], surface)

        # Shared image-texture bake target (also tagged + tracked for removal).
        _add_target_node(mat, image, state)

    return state


def teardown_curvature_target(obj, state):
    """Undo setup_curvature_target(). Safe to call after partial failure."""
    if state is None:
        return

    # Remove every node we added (this also drops their links, including our
    # temporary Emission -> Surface connection).
    _remove_added_nodes(state)

    # Restore the original Material Output surface link.
    for mat_name, info in state.get('surface_links', {}).items():
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.use_nodes:
            continue
        node_tree = mat.node_tree
        output_node = node_tree.nodes.get(info['output_node'])

        # If we created the output node, remove it again — there was nothing
        # connected originally, so there is nothing to restore.
        if info.get('created_output'):
            if output_node:
                try:
                    node_tree.nodes.remove(output_node)
                except (ReferenceError, RuntimeError):
                    pass
            continue

        if output_node is None or not info['from']:
            continue
        from_node = node_tree.nodes.get(info['from'][0])
        if from_node is None:
            continue
        from_socket = from_node.outputs.get(info['from'][1])
        if from_socket is None:
            continue
        node_tree.links.new(from_socket, _surface_input(output_node))

    _restore_active_nodes(state)
    _restore_material_slots(obj, state)


# --- Thickness bake target (inward AO -> Emission, EMIT pass) ----------------

_THICKNESS_DEFAULT_DISTANCE = 1.0


def _as_positive_distance(distance):
    if distance is None:
        return _THICKNESS_DEFAULT_DISTANCE
    return max(0.001, float(distance))


def _set_socket_default(node, socket_name, value):
    socket = node.inputs.get(socket_name)
    if socket is not None:
        socket.default_value = value


def setup_thickness_target(obj, image, distance=None):
    """Prepare obj so a type='EMIT' bake into `image` yields a thickness map.

    Per material: record and replace the Material Output's Surface link with an
    Emission shader driven by Ambient Occlusion sampled along the inverted
    surface normal, then add the image-texture bake target. Restore with
    teardown_thickness_target() - always pair in try/finally.
    """
    state = _new_state()
    _ensure_material_slots(obj, state)
    distance = _as_positive_distance(distance)

    for mat in _unique_materials(obj):
        node_tree = mat.node_tree
        nodes = node_tree.nodes

        output_node, created_output = _find_or_create_output(node_tree)
        surface = _surface_input(output_node)

        original_from = None
        for link in node_tree.links:
            if link.to_node == output_node and link.to_socket == surface:
                original_from = (link.from_node.name, link.from_socket.name)
                break

        state['surface_links'][mat.name] = {
            'output_node': output_node.name,
            'from': original_from,
            'created_output': created_output,
        }

        geo = nodes.new(type='ShaderNodeNewGeometry')
        geo.location = (-950, -100)
        invert = nodes.new(type='ShaderNodeVectorMath')
        invert.location = (-750, -100)
        invert.operation = 'SCALE'
        _set_socket_default(invert, "Scale", -1.0)

        ao = nodes.new(type='ShaderNodeAmbientOcclusion')
        ao.location = (-550, -100)
        _set_socket_default(ao, "Distance", distance)
        if hasattr(ao, "only_local"):
            ao.only_local = True

        emit = nodes.new(type='ShaderNodeEmission')
        emit.location = (-300, -100)

        for n in (geo, invert, ao, emit):
            n[TEMP_NODE_TAG] = True
            state['added_nodes'].append((mat, n))

        node_tree.links.new(geo.outputs["Normal"], invert.inputs["Vector"])
        node_tree.links.new(invert.outputs["Vector"], ao.inputs["Normal"])
        node_tree.links.new(ao.outputs["AO"], emit.inputs["Color"])
        node_tree.links.new(emit.outputs["Emission"], surface)

        _add_target_node(mat, image, state)

    return state


def teardown_thickness_target(obj, state):
    """Undo setup_thickness_target(). Safe to call after partial failure."""
    if state is None:
        return

    _remove_added_nodes(state)

    for mat_name, info in state.get('surface_links', {}).items():
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.use_nodes:
            continue
        node_tree = mat.node_tree
        output_node = node_tree.nodes.get(info['output_node'])

        if info.get('created_output'):
            if output_node:
                try:
                    node_tree.nodes.remove(output_node)
                except (ReferenceError, RuntimeError):
                    pass
            continue

        if output_node is None or not info['from']:
            continue
        from_node = node_tree.nodes.get(info['from'][0])
        if from_node is None:
            continue
        from_socket = from_node.outputs.get(info['from'][1])
        if from_socket is None:
            continue
        node_tree.links.new(from_socket, _surface_input(output_node))

    _restore_active_nodes(state)
    _restore_material_slots(obj, state)
