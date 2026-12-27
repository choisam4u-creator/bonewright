# bonewright

[![tests](https://github.com/choisam4u-creator/bonewright/actions/workflows/test.yml/badge.svg)](https://github.com/choisam4u-creator/bonewright/actions/workflows/test.yml) [![CodeQL](https://github.com/choisam4u-creator/bonewright/actions/workflows/codeql.yml/badge.svg)](https://github.com/choisam4u-creator/bonewright/actions/workflows/codeql.yml) [![license: MIT + GPL-3.0 (bpy_scripts)](https://img.shields.io/badge/license-MIT%20%2B%20GPL--3.0%20(bpy__scripts)-blue)](LICENSE) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue) ![Blender 5.2 LTS](https://img.shields.io/badge/Blender-5.2%20LTS-orange)

**Give it a character mesh (`.glb` / `.gltf`), get back a Blender rig you can animate** — Rigify controls,
skin weights on every vertex, and a pass/fail gate that tells you when the result should not be trusted.
Python drives the steps, `codex exec` fits joints, gates verify. [한국어](README.ko.md)

<p align="center">
  <img src="docs/media/rig-views.png" width="860"
       alt="Generated Rigify rig seen through the mesh from the front, the side and three-quarter">
</p>

## What it does for you

- **Rigs** humans and four-legged animals from a bare mesh (T- or A-pose), or reuses a skeleton the file already has.
  Sample results: [a capsule doll](examples/sample-output/capsule_doll.md) (73 deform bones) and
  [a four-legged capsule dog](examples/sample-output/capsule_dog.md) (110), both procedural.
- **Rigs anything else with limbs** (insects, monsters) as bone chains built from the mesh's own shape.
- **Refuses** meshes it cannot rig well instead of handing back a broken rig (`--force` overrides).
- **Retargets motion** — a BVH clip onto the new rig — and **exports** a game-ready GLB.

## Install

Needs Python 3.11 or later and Blender 5.2 LTS (or the `bpy` wheel). The CLI itself has no dependencies.

```bash
git clone https://github.com/choisam4u-creator/bonewright && cd bonewright
python3 -m venv .venv && source .venv/bin/activate   # Homebrew / Linux Python refuses a global pip install (PEP 668)
pip install .                 # or: pip install ".[headless]" to use the bpy wheel instead of Blender.app (Python 3.13)
bw doctor                     # checks that Blender or bpy is found (either one) and marks what is optional
```

In a new terminal, activate the venv
again before `bw`; if `bw` is still not found, `python3 -m bonewright` runs the same commands (`python3 -m bonewright doctor`).

## First run

Try it first on the character that ships with the repository — no model, no codex, 0 tokens:

```bash
bw rig tests/assets/quaternius_adventurer.glb --from-skeleton --no-judge   # reuses the file's own skeleton
bw rig character.glb          # your mesh; results land in runs/<run-id>/ (report path printed)
bw demo <run-id>              # mp4/gif of the rig moving through its IK controls (`bw rig` ends with this, run-id filled in, on its "next:" line)
bw export <run-id>            # deform-only GLB + skin, re-imported and checked
```

| your file | command |
|---|---|
| human or dog proportions, no skeleton | `bw rig x.glb` (add `--preset quadruped` for animals) |
| already has a skeleton | `bw rig x.glb --from-skeleton` (no fit call; add `--no-judge` for 0 tokens) |
| no skeleton and no preset fits | `bw rig x.glb --from-shape` |

A default `bw rig` run can make at most one model call: fit. The visual judge is off by default and live judge calls are blocked; only an explicitly requested mock judge can run. `--from-skeleton` / `--from-shape`
skip fit; combine either option with `--no-judge` for 0 model calls and no codex requirement.
`bw rig character.glb --no-judge` still leaves the fit model call enabled with the default backend.
`BW_BACKEND=mock` uses the mock backend for both stages: 0 model calls, no codex required.

**Language.** `bw --help`, `bw doctor` and `BLOCKED:` error messages are in English (Korean with `BW_LANG=ko` or a
`ko_*` locale). So are the per-gate rejection reasons listed under a `BLOCKED:` line and the `bw rig` / `bw motion`
progress log, the analysis warnings and errors that come from inside the Blender scripts, and the `bw bench` table and
run reports. The [guide](docs/GUIDE.md#rejection-gate) explains the rejection gate in English.

**Settings.** To stop typing the same flags, put them in `runs/config.json` in your project folder, e.g.
`{"lang": "en", "rig": {"rest_pose": "t"}}` fixes the model prompt language and bakes a T-pose rest on every run.
Flags still win over the file. Keys and defaults: [guide → Settings](docs/GUIDE.md#settings-runsconfigjson).

## What you get

<table>
<tr><th width="50%">The rig moved by its own IK controls</th><th width="50%">The same rig receiving a BVH walk</th></tr>
<tr>
<td><img src="docs/media/rig-ik.gif" width="320" alt="Rigged character raising both hands, lifting a knee and turning"></td>
<td><img src="docs/media/walk-retarget.gif" width="320" alt="The same character walking, retargeted from a BVH clip"></td>
</tr>
</table>

`bw rig tests/assets/quaternius_adventurer.glb --from-skeleton --no-judge`: 5,330 verts → 404 bones (71 deform), every
vertex weighted, all gates green, 0 tokens. Both clips are real output of `bw demo` and `bw motion` on that rig.
`bw rig mannequiny.glb` (a model call fits the bones): 7,136 verts → 410 bones (73 deform), all gates green.
On the benchmark, **63 / 66** assets rig with every gate green and **25 / 29** of the ones that can walk
retarget a walk cleanly (`python3 scripts/bench_score.py`).
To check retargeting yourself without any download, see [a sample retarget result](examples/sample-output/capsule_doll_motion.md)
(`python3 examples/rig_sample.py --motion`: a procedural 24-frame wave BVH, 18 of 19 joints mapped), and
[the same for four legs](examples/sample-output/capsule_dog_motion.md) (`--preset quadruped --motion`: a procedural walk, 20 of 20).

Status: **v0.3 (alpha)**. Development and local validation target macOS; the existing CI runs the test suite on Linux.

## More

- **[Full guide](docs/GUIDE.md)** — every flag, how joints are found, the rejection gate, motion retargeting,
  the benchmark and what the numbers do and do not mean.
- [examples/](examples/README.md) — reproduce mesh → rig (bone count and names table) with zero tokens; see [a sample result](examples/sample-output/capsule_doll.md) first.
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md)

## License

**MIT, except `bonewright/bpy_scripts/`, which is GPL-3.0-or-later** (code that `import bpy` is a derivative
work of Blender; `scripts/check_license_boundary.py` enforces the split in CI). Rendered images in
`docs/media/` come from other people's meshes (CC0) — see
[docs/media/ATTRIBUTION.md](docs/media/ATTRIBUTION.md). Details in the [guide](docs/GUIDE.md#license).
