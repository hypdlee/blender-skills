# Distal femur research agent · v2

The target is the portion of the femur inside a knee scan. The agent learns from local masks. It cannot segment raw radiographs, recover an entire femur from a cropped knee, or determine reliable patient anatomy from a single view. No clinical use, measurements for care, implants or surgical planning.

## Try it without medical data

From this folder in a Python 3.12 virtual environment, use a private work directory outside Git. Replace /private with your own path. Blender 4.3.2 was used for testing.

~~~sh
python -m pip install -r requirements.txt
python -m unittest -v
python test_knee.py /private/example
python knee.py /private/example/train /private/fusion --mri /private/example/test/mr.nii.gz --ap /private/example/ap.png --lateral /private/example/lat.png --landmarks /private/example/pairs.csv --blender blender
~~~

The example uses ellipsoids to test geometry only. Replace blender with the quoted path to the executable as needed. Omit --blender for mesh and numeric outputs only.

## Run on SKI10

Obtain [SKI10](https://ski10.grand-challenge.org/) under the applicable terms. This experiment uses the [YongchengYAO redistribution](https://huggingface.co/datasets/YongchengYAO/SKI10) at revision b0faac1ad2d9642e8a82d500495af4735ed361aa. Extract locally. The root should contain image/image-089.nii and label/labels-089.nii among the other cases. Keep data and derivatives private.

~~~sh
python benchmark.py /private/SKI10 --demo /private/demo --blender blender
~~~

One command trains on 20 cases, evaluates five others and exports three scenes for case 067. Omit both flags for JSON lines only. See [results and limitations](RESULTS.md). The adapter assumes the sagittal storage layout in this archive, using slice, column and reversed row as relative axes. Never use this override to infer patient laterality. The AP and lateral inputs are **ideal silhouettes computed from the answer masks**. This measures shape completion with known outlines. No real radiographs are included.

## Use your own training cohort

Each subdirectory of TRAIN must contain mr.nii.gz and a registered mask.nii.gz with femur label 1. Use at least three reviewed cases with consistent positioning, laterality, field of view and acquisition protocol. Keep test subjects separate. The agent resamples to a centered 80³ grid with 2 mm spacing. It can crop the anatomy and pad missing regions. Inspect the result against the source. The standard loader respects NIfTI coordinates. Use the dedicated benchmark for SKI10.

~~~sh
python knee.py TRAIN OUT1 --mri scan.nii.gz --blender blender
python knee.py TRAIN OUT2 --ap front.png --blender blender
python knee.py TRAIN OUT3 --ap front.png --lateral side.png --blender blender
python knee.py TRAIN OUT4 --mri scan.nii.gz --ap front.png --lateral side.png --landmarks pairs.csv --blender blender
~~~

- MRI accepts NIfTI or one classic MR DICOM series. A 32-tree random forest learns intensity, local contrast, gradients and position. It retrains per command. No pretrained weights ship with this repository.
- Projection inputs must be externally segmented 80×80 binary PNGs with white foreground on black, orthographically rectified to 2 mm per pixel. Superior is up, increasing rightward column is +R for AP and +A for lateral. Center both on the same 160 mm field as the training grid. Uncalibrated perspective views violate this model. Kernel regression weights training shapes by silhouette overlap and clips the average to the supplied views. Hidden depth comes from the training cohort.
- Fusion requires at least four corresponding noncoplanar landmarks. Provide a headerless CSV with six numbers per row, MRI x,y,z then projection x,y,z in millimetres relative to each grid center. Use RAS axes. Derive projection points from calibrated paired views. The rigid fit rejects RMS above 4 mm, an engineering guard only. Equal-weight averaging follows alignment. Check landmarks and residuals independently.
- The largest connected prediction is kept and interior holes filled. This may erase real features. If mesh checks fail, the agent tries a Gaussian field and rejects repairs changing over 5% of selected voxels. Closed surfaces can include artificial caps. No self-intersection or anatomical guarantee.

## Inspect in Blender

Open the .blend in Human mode. Blue marks low score ambiguity and orange high ambiguity using 1 − |2p − 1|. This is an uncalibrated heuristic. Clipping to a silhouette can create false certainty. The optional Smooth modifier starts disabled. Preserve the original and refine a copy with [Co-Design](../.claude/skills/blender-co-design/SKILL.md).

Review report.json for frame, repair, clipping and training information. grid.npz contains the binary prediction, ambiguity field, grid origin and spacing, in z,y,x array order. For projection and benchmark modes, interpret origin_ras_mm in the reported local frame. OBJ omits units and overlay. Keep all results outside source control.
