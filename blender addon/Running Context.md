# Blender AO Baker Addon — Running Context

*Living document. Migrated into the Cowork project at the start of Session 3 (2026-06-27), carried forward from the chat-project version (last updated end of Session 2).*

**How to use this doc:** sections marked **(evolves)** get rewritten in place each session; sections marked **(append-only)** grow over time; **(stable)** rarely changes. This file lives in the writable Cowork project folder so any chat working here can read and update it directly.

---

## 1. Project overview (stable)

Solo dev project: a Blender addon (potentially a small suite) targeting a real workflow pain point, with potential to sell on Blender Market, Gumroad, or Superhive. Leverages existing Blender + asset pipeline experience.

**Current direction:** automated AO/mask baker. Blender's native baking is functional but tedious — manual UV2 setup, per-material node wiring, Cycles config, cleanup. The addon collapses that into a one-click workflow.

**Positioning:** "Skip the Substance subscription for 80% of mask needs." Targets indie devs, asset sellers, and hobbyists who don't want a $20/mo dependency for basic wear/cavity/AO passes. Also useful for Blender → Substance Painter round-trips wanting cleaner bakes without manual setup.

**Why this project:** small, well-defined scope. Universal pain point — every texture artist hits it. Marcus is the target user, so he can validate as he builds. Sits naturally alongside a future "Marketplace Prep Kit" idea as a second product.

---

## 2. Scope and roadmap (evolves)

### v1 scope — **complete and verified end-to-end**

| Item | Status |
|---|---|
| One-click AO bake from selection | ✓ verified |
| Auto-handle bake UV (create or detect UV2) | ✓ verified (creates `UVMap_Bake` when needed) |
| Temporary material setup with full teardown | ✓ verified (no node graph pollution) |
| Resolution presets (512/1024/2048/4096) with auto-scaled ray distance | ✓ verified |
| Batch mode with per-object output names | ✓ verified |
| Direct export to watched folder (for SP round-tripping) | ✓ verified (live SP round-trip not yet tested) |

Internal v1 is done, and the original shippability gap (modal/progress UX) is now closed. AO, curvature, and thickness are implemented and have all been smoke-tested in Blender. The next work is productization/polish rather than core bake functionality.

### Current snapshot and future plan

**Where we are now (2026-06-28):**
- Core addon feature set is working: AO, curvature, and thickness maps all share the modal batch/progress/ESC base.
- Real Blender smoke tests have passed for the three map types.
- The worktree was checked after Session 5: `git status --short` was clean, `py -3.11 -m compileall .` passed, and the Python files had no NUL-byte corruption.
- The local shell cannot meaningfully validate Blender runtime APIs via `import bpy`; it only sees the stub/namespace module. Treat real in-Blender tests as the source of truth for API behavior.
- Packaging metadata is no longer placeholder: `__init__.py` uses `author = "Marcus"` and `blender_manifest.toml` uses `maintainer = "Marcus <weathersmar@gmail.com>"`.
- Release-candidate Blender smoke pass is complete on Blender 4.5.1 LTS: installed from a payload-only zip into an isolated Blender user profile, enabled cleanly, baked AO/curvature/thickness on a fresh cube, verified output PNGs were non-empty, and confirmed render/selection/material/UV state restored after success and after a bad-UV validation failure.

**Next practical work:**
1. Run a real Substance Painter watched-folder round-trip test. The output folder path works, but live SP refresh has not been verified.
2. Decide whether UV overlap detection belongs in v1.0 or v1.1. It is valuable, but it likely needs its own careful operator/mode-management pass.
3. Add an optional Cycles GPU/device toggle if the release target is buyer-facing rather than personal/internal.
4. Build the distribution zip from the working folder, not the stale `ao_baker.zip` from Session 1.
5. Re-test against Blender 5.1 / 5.2 LTS when those targets are available and relevant.

### Completed implementation paths

**Path A — Modal operator with progress bar. ✓ DONE and in-Blender verified (Session 4, 2026-06-27).**
Was the gate between "v1 scope complete" and "v1 shippable." A 4k bake locked Blender's UI silently for tens of seconds; a user paying $20–30 would assume it hung and force-quit.

*Implemented:* `AOBAKER_OT_bake_ao` now has `invoke` + `modal`. A timer (0.05s) drives one object per tick; `wm.progress_begin/update/end` plus `workspace.status_text_set` show "Baking AO… i/n" in the status bar; ESC cancels between objects (restores render state + selection, reports partial counts). `_bake_one` is unchanged — the modal just orchestrates the batch loop. `execute()` retained as a synchronous fallback for headless/scripted runs, sharing `_prepare`/`_bake_index`/`_cleanup`/`_report_summary`. `bpy.ops.object.bake()` is blocking per-call, so a single object's bake still freezes the UI — per-object feedback, not interruptible baking, as scoped. Logic verified via a stubbed-bpy harness (happy path, ESC mid-batch, execute fallback, no-mesh failure). **In-Blender smoke test passed (Session 4):** Marcus confirmed a multi-object batch shows the live status-bar count ("Baking AO… 1/4", etc.) bottom-left during the bake. Path A is closed.

**Path B — v1.1 curvature and thickness maps.**

*Curvature: ✓ DONE and in-Blender verified (Session 4, 2026-06-27).* Implemented as a new `EMIT`-based bake. The batch/progress/ESC orchestration was extracted from the AO operator into a shared base class (`AOBAKER_OT_bake_base`); AO and curvature now both subclass it and supply only their map-specific hooks (scene config, material wiring, bake pass type, label/suffix). Curvature drives each material's Material Output surface with an Emission node fed by a Geometry-node Pointiness output through a contrast ColorRamp, bakes `type='EMIT'`, and fully restores the original surface link on teardown. New "Bake Curvature" button sits under "Bake AO" in the N-panel. Curvature has its own UI settings section, including `curvature_contrast`, separate from AO-specific settings. Verified with the stubbed-bpy harness (AO regression after refactor, curvature happy path, exact node-graph restoration, no-material object, ESC mid-batch, EMIT-vs-AO scene config) and real in-Blender output testing.

*Thickness: ✓ DONE and in-Blender verified (Session 5, 2026-06-28).* Added as another shared-base `EMIT` bake (`AOBAKER_OT_bake_thickness`). The material hook emits an inward Ambient Occlusion signal using the inverted surface normal, with a user-facing `thickness_distance` setting that auto-scales when left at 0. The "Bake Thickness" button now sits under AO and Curvature. Marcus tested it in Blender and confirmed the output looks like it is working correctly. Path B is now closed at the code/feature level.

**Reasoning for A first:** shippability before scope. A polished one-map baker sells better than a janky three-map baker, and modal patterns learned here get reused for B. Claude and the prior checkpoints both recommended A first. **A is done and verified; B's curvature and thickness maps are now implemented and in-Blender verified.**

### Deferred punch list

1. **UV overlap detection** — needs its own pass. `bpy.ops.uv.select_overlap` requires Edit Mode and is awkward to drive from a baker.
2. **Cycles GPU toggle** — currently inherits scene device. Not blocking but a common buyer expectation.
3. **Substance Painter round-trip test** — output folder mechanism works; haven't pointed it at a real SP watched folder and confirmed live update.
4. **5.1 / 5.2 LTS smoke test** — 5.2 LTS ships July 2026; revisit then.

---

## 3. Dev environment (stable)

- **OS:** Windows
- **Editor:** VS Code with Python extension and Blender Development extension (Jacques Lucke)
- **Blender:** 4.5 LTS (primary target; supported until July 2027). Will smoke-test against 5.1 stable and 5.2 LTS once it ships in July 2026.
- **Python:** 3.11 installed to match Blender 4.5's bundled Python. Also have 3.12, 3.13, 3.14 from prior work. Using the Windows `py` launcher (`py -3.11 ...`) for anything addon-related.
- **Type stubs:** `fake-bpy-module-4.5` installed via `py -3.11 -m pip install fake-bpy-module-4.5`
- **Working folder:** `C:\dev\ao_baker\` (the inner folder containing `__init__.py` — opened directly in VS Code, not a parent)
- **Workflow:** `Blender: Start` to launch, `Blender: Reload Addons` for hot reload
- **Output folder:** set in addon preferences
- **Version control:** git repo at `C:\dev\ao_baker\ao_baker` (initialized Session 4). Commits run from **Windows PowerShell**, not the sandbox — the Cowork file bridge can't drive git. Cadence: commit at working milestones (`git add -A; git commit -m "..."`); optional `save.bat` in `C:\dev\ao_baker` prompts for a message and commits on double-click.

---

## 4. Project layout (evolves)

```
ao_baker/
├── blender_manifest.toml      # Extension manifest, targets Blender 4.5+
├── __init__.py                # Registration entry point + bl_info dict + get_preferences() helper
├── properties.py              # Scene.ao_baker settings (resolution, output, samples, ao_distance, margin)
├── preferences.py             # Addon-level default watched folder
├── core/
│   ├── uv_handling.py         # ensure_bake_uv / set_active_uv_for_bake / restore_active_uv
│   │                          # + validate_bake_uv, UVValidationError, UVValidationResult, _polygon_uv_area
│   ├── material_setup.py      # setup_bake_target/teardown_bake_target (AO) +
│   │                          # setup_curvature_target + setup_thickness_target (EMIT) + shared slot/target helpers
│   └── bake_engine.py         # Image creation, render-state save/restore, disk save, configure_for_ao_bake + configure_for_emit_bake
├── operators/
│   ├── bake_base.py           # AOBAKER_OT_bake_base — shared modal/progress/ESC batch orchestration
│   ├── bake_ao.py             # AOBAKER_OT_bake_ao — AO subclass (type='AO')
│   ├── bake_curvature.py      # AOBAKER_OT_bake_curvature — curvature subclass (type='EMIT')
│   └── bake_thickness.py      # AOBAKER_OT_bake_thickness — thickness subclass (type='EMIT')
├── tools/
│   └── release_candidate_smoke.py  # Blender background RC smoke test, installs payload zip into isolated profile
└── ui/
    └── panels.py              # AOBAKER_PT_main in the 3D View N-panel under "Bake"
```

**Module-level notes:**

- `core/` has no UI or operator dependencies — pure logic — so v1.1 curvature/thickness reuse it directly.
- `__init__.py` must define `get_preferences` and `package` **before** the submodule imports, because `operators/bake_ao.py` does `from .. import get_preferences` at module load.
- `blender_manifest.toml` and the `bl_info` dict in `__init__.py` coexist — both required for Jacques Lucke's extension to load while keeping manifest distribution-ready.

---

## 5. Design decisions (append-only log)

*Newer entries at the bottom.*

**Auto-scaling on `samples=0` / `ao_distance=0`.**
- Samples: 32/64/128/256 for 512/1k/2k/4k.
- AO distance: 0.5/1.0/2.0/4.0 (assumes ~1m-scale geometry).

**AO ray distance via `world.light_settings.distance`.**
Where Cycles reads it for AO bakes in 4.x. Confirmed working in 4.5 (was the API risk from session 1; resolved session 2).

**Material swap approach: inject, don't replace.**
Keep originals, inject tagged temp image-texture node, restore after. Full teardown tracks original active node per material, filled empty slots, and appended slots.

**Output format: 16-bit grayscale PNG, Non-Color colorspace.**
sRGB on a mask warps values silently — critical detail.

**Validation philosophy: hard-fail on degenerate, soft-warn on out-of-bounds.**
Zero-area UVs always produce wrong output (black patches at a single texel). Out-of-bounds UVs are legitimate for UDIM/tiled layouts — warn but don't block.

**Skip-and-continue over abort-batch.**
One bad mesh in a 20-object batch shouldn't lose 19 good bakes. Mirrors how a build system handles per-file compilation errors.

**Typed exception (`UVValidationError`) over return-code-checking.**
Lets `_bake_one` raise out of per-object work and the outer `try/except` discriminate cleanly.

**UV overlap detection deferred from v1.**
`bpy.ops.uv.select_overlap` requires Edit Mode and is awkward to drive from a baker. Real check, deserves its own pass later.

**Shared base operator for all map types (Session 4).**
The batch loop, timer-driven progress, ESC handling, render/selection snapshot, and `_bake_one` template all live in `AOBAKER_OT_bake_base`. Concrete operators override four hooks: `_configure_scene`, `_setup_bake_material`, `_teardown_bake_material`, and the `MAP_LABEL`/`MAP_SUFFIX`/`BAKE_TYPE` class attrs. The base is intentionally **not registered** (no `bl_idname`); only subclasses are. This makes the upcoming thickness map a ~30-line subclass.

**Curvature = EMIT bake, not a dedicated pass.**
Blender has no native curvature bake. We rewire each material's Output→Surface to an Emission node fed by `ShaderNodeNewGeometry.Pointiness` → ColorRamp → Emission, then bake `type='EMIT'` into the active image-texture node. ColorRamp stops at 0.4/0.6 stretch Pointiness (which clusters near 0.5) into usable contrast: convex→white, concave→black, flat→mid-grey.

**Curvature teardown must restore the surface link verbatim.**
Setup records the original `Output.Surface` incoming link as `(from_node_name, from_socket_name)` before replacing it. Teardown removes all added nodes (which drops their links), then reconnects the recorded source. If no output node existed and we created one, it's removed again rather than restored. The harness asserts the post-teardown node-name set and surface link match the pre-bake snapshot exactly.

---

## 6. Gotchas + lessons (append-only)

**Jacques Lucke's "Blender Development" VS Code extension requires legacy `bl_info` format.** Manifest alone gives `ADDONS_TO_LOAD []`. Fix: keep BOTH `blender_manifest.toml` AND a `bl_info` dict in `__init__.py`.

**VS Code must be opened at the addon folder itself** (containing `__init__.py`), not a parent. Nested `dev/ao_baker/ao_baker/` confuses the extension.

**Workspace trust must be enabled** or the Blender Development extension stays disabled silently.

**Circular import risk in `__init__.py` ordering.** `get_preferences` and `package` must be defined before submodule imports because operators import them at module load.

**Including-the-full-file lesson.** When delivering a "paste this over the current file" rewrite, include every class/function the file needs, even small typed exceptions. (`UVValidationError` was mentioned in a footnote rather than pasted, broke the first bad-UV test with `AttributeError`.)

**UV layer confusion during validation testing.** Scaled the wrong UV layer (default) while the addon was baking to `UVMap_Bake`. To actually test validation, delete `UVMap_Bake` first so the addon recreates it from the broken UVs.

**Cowork file bridge blocks deletes / renames / truncation (Session 4, root-caused).** The Linux sandbox ↔ Windows-folder bridge can create and write files but cannot delete, rename, or truncate them (confirmed: a sandbox `rm` of a scratch file returns "Operation not permitted"). Two consequences:
1. The Write/Edit tool corrupts files when **overwriting** — it can't shrink a file, so the old tail is left as trailing NUL bytes or the write lands partway, sometimes on a valid-syntax boundary (`os.path.dirnam`, `bake_curvatu`) so a parse check passes while the code is wrong.
2. Git cannot run from the sandbox at all — it needs lock files + renames, which are blocked (a sandbox `git init` left a half-written, unremovable `.git`).

Mitigations now standard: write code via **shell `cat >` heredoc / `sed`** (these truncate correctly — reliable), never the Write/Edit tool for existing files; after a batch, **byte-compile the package and grep for NUL bytes**; run **git from Windows PowerShell**, not the sandbox.

---

## 7. Current state of files (evolves)

- `core/uv_handling.py` — includes `UVValidationError`, `UVValidationResult`, `_polygon_uv_area`, `validate_bake_uv`, plus the original `ensure_bake_uv`, `set_active_uv_for_bake`, `restore_active_uv`.
- `operators/bake_base.py` — shared modal operator base: `invoke`/`modal`/`execute`, timer-driven one-object-per-tick batch, status-bar progress, ESC-to-cancel, render/selection snapshot+restore, and the `_bake_one` template (UV resolve → validate → set bake UV → create image → `_setup_bake_material` hook → bake `BAKE_TYPE` → save → `_teardown_bake_material` hook). Not registered.
- `operators/bake_ao.py` — thin AO subclass: `configure_for_ao_bake` + auto AO distance, `type='AO'`, AO material hooks.
- `operators/bake_curvature.py` — thin curvature subclass: `configure_for_emit_bake`, `type='EMIT'`, curvature material hooks.
- `operators/bake_thickness.py` — thin thickness subclass: `configure_for_emit_bake`, `type='EMIT'`, thickness material hooks.
- `core/material_setup.py` — AO target functions, curvature target functions (Pointiness→ColorRamp→Emission rewire + restore), thickness target functions (inward AO→Emission), and shared slot/target-node/teardown helpers.
- `core/bake_engine.py` — adds `configure_for_emit_bake` alongside `configure_for_ao_bake`.
- `ui/panels.py` — "Bake AO", "Bake Curvature", and "Bake Thickness" buttons in the N-panel "Bake" tab, with separate Advanced sections for shared settings, AO settings, curvature settings, and thickness settings.
- `tools/release_candidate_smoke.py` — real-Blender background smoke test. Builds a payload-only install zip, installs/enables the addon into an isolated Blender user profile, bakes AO/curvature/thickness, checks non-empty outputs, and verifies state restoration after success and bad-UV failure.
- Validation + skip/failure tracking preserved across both map types.
- The original `ao_baker.zip` from session 1 is stale — the working folder is the source of truth.

---

## 8. Session history (compressed, append-only)

**Session 1 — Scaffold and first load.**
Full project structure built. Addon loads in Blender 4.5, panel renders in N-panel → "Bake" tab. Resolved manifest + `bl_info` coexistence, VS Code folder-nesting issue, workspace trust, circular import ordering in `__init__.py`.

**Session 2 — v1 verification + UV validation.**
Verified bakes on quad sphere (convex), Suzanne (concave), Suzanne batch (two copies), and Suzanne + broken Suzanne (skip path). AO distance via `world.light_settings.distance` confirmed in 4.5. Added UV validation (`UVValidationError`, `UVValidationResult`, `_polygon_uv_area`, `validate_bake_uv`) and wired it into the operator with skip/failure separation. v1 scope complete.

**Session 3 — Cowork migration + Path A (modal/progress), 2026-06-27.**
Migrated the project into the Cowork ecosystem. Confirmed read/write access to the live addon folders and read-only access to the imported chat-project knowledge. Recreated this running context as a writable living doc in the Cowork project. Chose Path A and implemented it: converted `AOBAKER_OT_bake_ao` to a modal operator (timer-driven, one object per tick, status-bar progress, ESC-to-cancel) while keeping a synchronous `execute()` fallback and the unchanged `_bake_one` core. Verified logic with a stubbed-bpy harness. Still owed: real in-Blender smoke test of the progress UX. Path B (curvature/thickness) deferred to a later session.

**Session 4 — Path A confirmed + Path B curvature, 2026-06-27.**
Marcus confirmed Path A's progress UX works in Blender (live "Baking AO… i/n" status on a multi-object batch) — Path A closed. Implemented and validated Path B curvature: extracted the modal/progress/ESC orchestration into a shared base operator (`AOBAKER_OT_bake_base`), reworked AO onto it, and added `AOBAKER_OT_bake_curvature` (EMIT bake; Pointiness→ColorRamp→Emission surface rewire with verbatim teardown). Added `configure_for_emit_bake`, curvature material setup/teardown + shared slot helpers, a "Bake Curvature" panel button, and a separate curvature settings section with `curvature_contrast`. Verified with an expanded stubbed-bpy harness (AO regression, curvature happy path, exact node-graph restoration, no-material object, ESC mid-batch, scene config) and in Blender. Whole package byte-compiles clean. Next up: thickness (next subclass). Also root-caused the file-write corruption seen this session (the sandbox↔Windows bridge blocks delete/rename/truncate) and stood up git — baseline commit at `C:\dev\ao_baker\ao_baker` — as the audit/undo layer; future code writes go through the shell rather than the Write/Edit tool.

**Session 5 - Path B thickness verified, 2026-06-28.**
Implemented thickness as the third map type: `AOBAKER_OT_bake_thickness` subclasses the shared base, uses `configure_for_emit_bake`, and wires materials through an inward Ambient Occlusion signal built from inverted normals into Emission. Added `thickness_distance` with resolution-based auto-scaling, registered the operator, and added the "Bake Thickness" UI button/settings section. Package byte-compiled clean and Python files were checked for NUL-byte corruption after edits. Marcus tested the feature in Blender and confirmed it looks like it is working correctly. Path B is now closed for AO + curvature + thickness.

**Session 6 - Future plan/context refresh, 2026-06-28.**
Reviewed the running context against the current code after AO, curvature, and thickness were all complete. Confirmed the repo was clean, byte-compilation passed, no Python files contained NUL bytes, and the registration chain matched the documented three-operator setup. Updated Section 2 so future sessions start from the correct state: core bake functionality is done; remaining work is release/product polish (metadata, release-candidate smoke test, Substance Painter round-trip, optional UV overlap detection, optional GPU/device control, distribution zip, and future Blender-version smoke tests).

**Session 7 - Metadata cleanup started, 2026-06-28.**
Started the future-plan list by replacing public package placeholders: `bl_info["author"]` is now `Marcus`, and `blender_manifest.toml` uses `Marcus <weathersmar@gmail.com>` as the maintainer. Ran `py -3.11 -m compileall .` successfully afterward. The next item is the focused release-candidate Blender pass.

**Session 8 - Release-candidate Blender smoke pass, 2026-06-28.**
Added `tools/release_candidate_smoke.py` and ran it through `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe --background --factory-startup` with isolated `BLENDER_USER_CONFIG`, `BLENDER_USER_SCRIPTS`, and `BLENDER_USER_DATAFILES` under `C:\tmp\ao_baker_blender_user`. The test builds a payload-only zip (excluding `.git`, docs, tools, and caches), installs/enables it through Blender's preferences operators, creates a fresh cube with UVs/material, bakes AO/curvature/thickness at 512 px, and verifies non-empty PNG outputs. It also creates a degenerate-UV cube and confirms the operator cancels/skips while restoring render, selection, material node, and active-render-UV state. Output files were written to `%TEMP%\ao_baker_rc_smoke` and `py -3.11 -m compileall .` plus the NUL-byte scan passed afterward. The next productization task is the real Substance Painter watched-folder round-trip.
