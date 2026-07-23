# AO Baker

One-click ambient occlusion and mask baking for Blender.

AO Baker adds a simple **Bake** panel to the 3D viewport sidebar that bakes
Ambient Occlusion, Curvature, and Thickness maps from your selected mesh with
sensible defaults — no node setup required.

## Features

- **Ambient Occlusion** — cavity/contact shadow map with adjustable ray distance.
- **Curvature** — convex/concave edge map with a contrast control.
- **Thickness** — inward-thickness map for translucency and wear masks.
- **Auto-scaling defaults** — samples and ray distances scale with resolution
  (512 / 1K / 2K / 4K) when left at `0`.
- Configurable resolution, UV island margin, and output folder.

## Requirements

- Blender **4.5.0** or newer
- Cycles render engine (used for baking)

## Installation

1. Download this repository as a ZIP (green **Code** button → **Download ZIP**),
   or clone it:
   ```
   git clone https://github.com/DistantXSPACE/blender-ao-baker.git
   ```
2. In Blender, go to **Edit > Preferences > Add-ons**.
3. Click the dropdown (top-right) → **Install from Disk...** and select the ZIP,
   or point it at the addon folder.
4. Enable **AO Baker** in the add-ons list.

## Usage

1. Select the mesh you want to bake. Make sure it has a UV map.
2. Open the sidebar in the 3D viewport (press **N**) and select the **Bake** tab.
3. Set your **Resolution** and **Output Folder**.
4. Optionally tweak the **Advanced** settings (samples, margin, AO distance,
   curvature contrast, thickness distance). Leave the `0` defaults to auto-scale.
5. Click **Bake AO**, **Bake Curvature**, or **Bake Thickness**.

Baked maps are written to the chosen output folder (or the default watched
folder set in the addon preferences).

## Settings

| Setting | Description |
| --- | --- |
| Resolution | Output size: 512, 1024, 2048, or 4096. |
| Output Folder | Where baked maps are saved. Blank uses the preferences default. |
| Samples | Cycles samples. `0` auto-scales with resolution. |
| Margin | UV island padding in pixels. |
| AO Distance | Max ray distance for AO. `0` auto-scales with resolution. |
| Curvature Contrast | Edge contrast around mid-grey (0–1). |
| Thickness Distance | Max inward ray distance. `0` auto-scales with resolution. |

## License

GPL-3.0-or-later.

## Author

Marcus ([@DistantXSPACE](https://github.com/DistantXSPACE))
