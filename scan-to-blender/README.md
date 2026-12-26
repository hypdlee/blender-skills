# Scan to Blender

From the repository root, run `cd scan-to-blender` before using the commands below.

- [General MRI, mask and projection previews](agent.py)
- [Knee reconstruction agent](knee.py) and [setup guide](KNEE.md)
- [Blender scene exporter](scene.py)
- [Benchmark](benchmark.py) and [pilot results](RESULTS.md)

For knee or distal femur requests, read [v2 instructions](KNEE.md) first. Prefer a supplied reviewed mask. Use knee.py for learned inference with a compatible local training cohort. Never silently substitute a thresholded region for the requested anatomy. See [pilot results](RESULTS.md).

## General preview workflow

Run locally with de-identified inputs. Keep all inputs and outputs outside the checkout. Never upload scans, meshes, metadata or screenshots. Use a new private output directory per run.

1. Determine whether the user supplied a segmentation, raw MR volume, or exported projection. Ask for the label number if a multiclass target is unclear. A lone MR slice needs a volume. Never pass it as an X-ray.
2. Use the commands below. Prefer a supplied segmentation for a named structure. If only raw MR is available, clearly identify the result as a bright-region preview. For projection input explain that the entire depth is invented. Never claim anatomical accuracy.
3. Inspect report.json and verify triangle count, units, bounds and boundary_capped. Flag any artificial closures. Stop on errors. Do not silently change modalities or substitute a model.
4. Report the output path and limitations. Leave design_turn at Human. Use the [Blender Co-Design workflow](../.claude/skills/blender-co-design/SKILL.md) for subsequent edits on a duplicate.

## Run from this folder

Use Python 3.12 in a virtual environment and Blender 4.3 on PATH. On Windows replace blender with the quoted full path to blender.exe if needed.

~~~sh
python -m pip install -r requirements.txt
python -m unittest -v
python agent.py /private/scan.nii.gz /private/run1 --blender blender
python agent.py /private/MR_series /private/run2 --blender blender
python agent.py /private/labels.nii.gz /private/run3 --mode mask --label 7 --blender blender
python agent.py /private/projection.png /private/run4 --blender blender
~~~

Omit --blender for OBJ and JSON only. OBJ lacks embedded units. The Blender scene uses one unit per millimetre for volumes. Coordinates follow right, anterior, superior (RAS).

## Limits

This deterministic agent uses no trained anatomy model. It processes inputs separately. Raw MRI uses Otsu thresholding and the largest bright component. Artifacts can dominate. For a specific structure supply a reviewed binary 0/1 or integer label NIfTI with millimetre units and valid affine. DICOM support targets one classic uniformly spaced single-frame MR series per folder. Surface extraction uses marching cubes with zero padding. Cropped surfaces can be artificially closed.

Use a cropped, bright-on-dark PNG, JPEG or TIFF projection, ideally a silhouette without annotations. The agent downsamples to 512 pixels maximum and assigns symmetric thickness from distance to the outline. Overlap and internal anatomy cannot be resolved. No X-ray DICOM or calibrated depth support.

A closed mesh can still be anatomically wrong. Synthetic tests cover geometry and routing only. Research visualization only. Exclude diagnosis, treatment planning and medical fabrication.
