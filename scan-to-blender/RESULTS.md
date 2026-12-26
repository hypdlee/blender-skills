# Distal femur pilot results

[Reproduce the experiment](KNEE.md) with benchmark.py. SKI10 cases 067, 073, 072, 066 and 099 were excluded from model fitting. Training IDs are fixed in benchmark.py. Five cases provide an engineering check only. The repair rule was revised after seeing case 073 fail, so these are development results. No external validation.

| Input | Mean Dice | Mean surface distance (mm) | Mean pooled HD95 (mm) |
|---|---:|---:|---:|
| MRI | 0.8897 | 2.07 | 8.06 |
| AP | 0.8651 | 2.22 | 5.32 |
| BOTH | 0.8719 | 2.11 | 5.32 |

AP and BOTH use ideal binary outlines projected directly from the reference masks. BOTH adds the orthogonal side outline. This gives the shape estimator information unavailable from raw radiographs. Do not compare these numbers as competing clinical modalities.

| Case | MRI Dice | AP Dice | BOTH Dice |
|---|---:|---:|---:|
| 067 | 0.9667 | 0.8681 | 0.8657 |
| 073 | 0.7994 | 0.8442 | 0.8484 |
| 072 | 0.8548 | 0.8267 | 0.8468 |
| 066 | 0.9740 | 0.8964 | 0.8886 |
| 099 | 0.8537 | 0.8901 | 0.9102 |

The second view improved Dice in three cases and reduced it in two. Surface distances pool both directions between boundary voxel centers at 2 mm resolution. HD95 is the 95th percentile of that pool per case. Scores use the final binary grids, before any optional Blender smoothing. All 15 meshes passed closure, winding and positive volume checks after the MRI case 073 fallback. Its pooled HD95 was 12.81 mm. Good average overlap can conceal substantial local errors.

Fusion and rigid registration were tested on synthetic inputs only. The overlay is uncalibrated. The source archive, masks, meshes and model data are excluded from Git.
