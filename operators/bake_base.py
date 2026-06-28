"""Shared base for the batch bake operators (AO, curvature, …).

Every map type bakes the same way at the batch level: snapshot scene + selection,
walk the selected meshes one at a time on a timer so the status bar can report
progress, allow ESC to cancel between objects, then restore everything. The only
things that differ between map types are:

  - how the scene is configured for the bake (`_configure_scene`),
  - the temporary material wiring (`_setup_bake_material` / `_teardown_bake_material`),
  - the `bpy.ops.object.bake()` pass type (`BAKE_TYPE`),
  - and the human-facing label / output-name suffix (`MAP_LABEL` / `MAP_SUFFIX`).

Subclasses override those hooks and inherit the whole modal/synchronous machine.
`bpy.ops.object.bake()` is blocking per-call, so a single object's bake still
freezes the UI — the goal here is per-object feedback and ESC-between-objects,
not interruptible baking.

This class is intentionally NOT registered: it has no `bl_idname` and is never
invoked directly. Only its concrete subclasses are registered.
"""

import os
import bpy
from bpy.types import Operator

from .. import get_preferences
from ..core import bake_engine, material_setup, uv_handling


class AOBAKER_OT_bake_base(Operator):
    bl_options = {'REGISTER'}

    # --- Subclass contract ----------------------------------------------------
    # Human-facing name used in the status bar and reports (e.g. "AO").
    MAP_LABEL = "Map"
    # Suffix appended to the object name for the image + file (e.g. "AO" -> "Cube_AO").
    MAP_SUFFIX = "MAP"
    # The bpy.ops.object.bake() pass type for this map (e.g. 'AO', 'EMIT').
    BAKE_TYPE = 'AO'

    # Timer interval between objects. Small enough to feel responsive, large
    # enough to let the status bar redraw between blocking bake calls.
    _TICK = 0.05

    @classmethod
    def poll(cls, context):
        if context.mode != 'OBJECT':
            return False
        return any(o.type == 'MESH' for o in context.selected_objects)

    # --- Hooks subclasses override -------------------------------------------

    def _configure_scene(self, context, scene, settings, samples):
        """Mutate the scene for this bake type. Render state is already saved.

        Subclasses must implement. `samples` is the resolved (already
        auto-scaled) Cycles sample count.
        """
        raise NotImplementedError

    def _setup_bake_material(self, obj, image):
        """Wire `obj`'s materials so the bake lands in `image`. Returns a state
        object to hand back to `_teardown_bake_material`. Subclasses implement."""
        raise NotImplementedError

    def _teardown_bake_material(self, obj, state):
        """Undo `_setup_bake_material`. Subclasses implement."""
        raise NotImplementedError

    # --- Entry points ---------------------------------------------------------

    def invoke(self, context, event):
        """Interactive run: prepare, then drive the batch from a timer."""
        if not self._prepare(context):
            return {'CANCELLED'}

        wm = context.window_manager
        self._total = len(self._objects)
        wm.progress_begin(0, self._total)
        self._set_status(context, f"Baking {self.MAP_LABEL}… 0/{self._total}")

        self._timer = wm.event_timer_add(self._TICK, window=context.window)
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        """Synchronous fallback (no progress bar, blocks until done)."""
        if not self._prepare(context):
            return {'CANCELLED'}
        try:
            for i in range(len(self._objects)):
                self._bake_index(context, i)
        finally:
            self._cleanup(context)
        return self._report_summary()

    def modal(self, context, event):
        if event.type == 'ESC':
            self._end_modal(context)
            self._cleanup(context)
            self.report({'WARNING'}, self._cancel_message())
            return {'CANCELLED'}

        if event.type == 'TIMER':
            if self._index >= self._total:
                self._end_modal(context)
                self._cleanup(context)
                result = self._report_summary()
                return {'FINISHED'} if 'FINISHED' in result else {'CANCELLED'}

            self._bake_index(context, self._index)
            self._index += 1

            wm = context.window_manager
            wm.progress_update(self._index)
            self._set_status(context, f"Baking {self.MAP_LABEL}… {self._index}/{self._total}")
            # Nudge the N-panel / status bar to repaint between bakes.
            if context.area:
                context.area.tag_redraw()
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}

    # --- Setup / teardown shared by both paths -------------------------------

    def _prepare(self, context):
        """Resolve params, snapshot state, configure the scene. Returns bool.

        On failure, reports the error and returns False. On success, populates
        the per-run instance state used by both the modal and synchronous paths.
        """
        scene = context.scene
        settings = scene.ao_baker
        self._settings = settings
        prefs = get_preferences(context)

        # --- Resolve output folder (per-scene override > addon default) ---
        output_dir = settings.output_dir.strip() or prefs.default_output_dir
        if not output_dir:
            self.report(
                {'ERROR'},
                "No output folder set — configure one in addon preferences or the panel.",
            )
            return False

        mesh_objects = [o for o in context.selected_objects if o.type == 'MESH']
        if not mesh_objects:
            self.report({'ERROR'}, "No mesh objects selected.")
            return False

        # --- Resolve common bake parameters -------------------------------
        self._resolution = int(settings.resolution)
        self._output_dir = output_dir
        samples = (
            settings.samples
            if settings.samples > 0
            else bake_engine.auto_samples_for_resolution(settings.resolution)
        )

        # --- Snapshot render + selection state ----------------------------
        self._render_state = bake_engine.save_render_state(scene)
        self._configure_scene(context, scene, settings, samples)

        self._original_active = context.view_layer.objects.active
        self._original_selection = [o for o in context.selected_objects]

        self._objects = mesh_objects
        self._index = 0
        self._total = len(mesh_objects)
        self._baked_paths = []
        self._failures = []
        self._skipped = []
        self._timer = None
        return True

    def _bake_index(self, context, i):
        """Bake one object by index, routing errors into skip/failure lists."""
        obj = self._objects[i]
        try:
            path = self._bake_one(context, obj, self._resolution, self._output_dir)
            self._baked_paths.append(path)
        except uv_handling.UVValidationError as exc:
            self._skipped.append((obj.name, str(exc)))
            self.report({'WARNING'}, f"{obj.name}: skipped — {exc}")
        except Exception as exc:
            self._failures.append((obj.name, str(exc)))
            self.report({'WARNING'}, f"{obj.name}: {exc}")

    def _cleanup(self, context):
        """Restore render settings and selection. Safe to call once per run."""
        scene = context.scene
        bake_engine.restore_render_state(scene, self._render_state)

        for o in list(context.selected_objects):
            o.select_set(False)
        for o in self._original_selection:
            if o.name in context.view_layer.objects:
                o.select_set(True)
        if self._original_active and self._original_active.name in context.view_layer.objects:
            context.view_layer.objects.active = self._original_active

    def _end_modal(self, context):
        """Tear down modal-only resources (timer, progress, status text)."""
        wm = context.window_manager
        if self._timer is not None:
            wm.event_timer_remove(self._timer)
            self._timer = None
        wm.progress_end()
        self._set_status(context, None)

    @staticmethod
    def _set_status(context, text):
        ws = getattr(context, "workspace", None)
        if ws is not None:
            ws.status_text_set(text)

    # --- Reporting -----------------------------------------------------------

    def _report_summary(self):
        if self._baked_paths:
            out_dir_abs = bpy.path.abspath(self._output_dir)
            msg = f"Baked {len(self._baked_paths)} {self.MAP_LABEL} map(s) to {out_dir_abs}"
            if self._skipped:
                msg += f" — skipped {len(self._skipped)} with UV issues"
            if self._failures:
                msg += f" — {len(self._failures)} failed"
            self.report({'INFO'}, msg)
            return {'FINISHED'}

        if self._skipped or self._failures:
            return {'CANCELLED'}
        return {'FINISHED'}

    def _cancel_message(self):
        done = len(self._baked_paths)
        remaining = self._total - self._index
        msg = f"{self.MAP_LABEL} bake cancelled — {done} baked, {remaining} not started"
        if self._skipped:
            msg += f", {len(self._skipped)} skipped"
        return msg

    # --- Per-object work (shared template; material wiring is subclass-specific)

    def _bake_one(self, context, obj, resolution, output_dir):
        """Bake one object's map. Returns the saved file path on success.

        Identical for every map type except the material wiring (delegated to the
        `_setup_bake_material` / `_teardown_bake_material` hooks) and the bake
        pass type (`BAKE_TYPE`).
        """
        # 1. Resolve bake UV.
        bake_uv = uv_handling.ensure_bake_uv(obj)

        # 2. Validate it before touching any other state.
        validation = uv_handling.validate_bake_uv(obj, uv_layer_name=bake_uv)
        for msg in validation.messages:
            # Soft warnings (out-of-bounds) get surfaced even on success.
            self.report({'WARNING'}, msg)
        if not validation.ok:
            raise uv_handling.UVValidationError(
                f"fix UVs and try again ({validation.degenerate_faces} "
                f"degenerate face(s) on '{bake_uv}')"
            )

        # 3. Activate the bake UV for rendering.
        previous_uv = uv_handling.set_active_uv_for_bake(obj, bake_uv)

        # 4. Create a fresh image to bake into.
        image_name = f"{obj.name}_{self.MAP_SUFFIX}"
        image = bake_engine.create_bake_image(image_name, resolution)

        # 5. Wire up the temporary bake materials (map-type specific).
        mat_state = self._setup_bake_material(obj, image)

        try:
            # 6. Make obj the sole selected and active object for the bake call.
            for o in list(context.selected_objects):
                o.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj

            # 7. Run the bake.
            result = bpy.ops.object.bake(type=self.BAKE_TYPE)
            if 'CANCELLED' in result:
                raise RuntimeError("bpy.ops.object.bake returned CANCELLED")

            # 8. Write to disk.
            output_path = os.path.join(
                bpy.path.abspath(output_dir), f"{image_name}.png"
            )
            return bake_engine.save_image_to_disk(image, output_path)
        finally:
            # Always tear down — even if the bake threw.
            self._teardown_bake_material(obj, mat_state)
            uv_handling.restore_active_uv(obj, previous_uv)
