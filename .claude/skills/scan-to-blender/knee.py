"""Distal femur research baseline. Train from local paired cases at runtime."""
import argparse
import json
from pathlib import Path
import numpy as np
import SimpleITK as sitk
from PIL import Image
from scipy import ndimage as ndi
from sklearn.ensemble import RandomForestClassifier
from agent import check, volume, surface, save

N = 80
STEP = 2.
GRID = (N,) * 3


def sample(im, mask=False, reference=None):
    """Centered RAS grid. Index order in NumPy is superior, anterior, right."""
    reference = im if reference is None else reference
    center = np.array(reference.TransformContinuousIndexToPhysicalPoint(
        ((np.array(reference.GetSize()) - 1) / 2).tolist()))
    direction = np.diag([-1., -1., 1.])
    origin = center - direction @ np.full(3, STEP * (N - 1) / 2)
    res = sitk.Resample(im, GRID, sitk.Transform(),
                        sitk.sitkNearestNeighbor if mask else sitk.sitkLinear,
                        origin.tolist(), [STEP]*3, direction.ravel().tolist(), 0, sitk.sitkFloat32)
    arr = sitk.GetArrayFromImage(res)
    check(np.isfinite(arr).all(), 'Nonfinite volume')
    return arr, direction @ origin


def features(a):
    lo, hi = np.percentile(a, [1, 99.5])
    check(hi > lo, 'No intensity range')
    x = np.clip((a-lo)/(hi-lo), 0, 1)
    cols = [x, *np.indices(GRID, dtype=np.float32)]
    for sigma in (1, 3, 6):
        mean = ndi.gaussian_filter(x, sigma)
        cols.extend([mean, x-mean, ndi.gaussian_gradient_magnitude(x, sigma)])
    return np.stack(cols, axis=-1).reshape(x.size, -1)


def train(cases, need_mri):
    rng = np.random.default_rng(23)
    masks, xs, ys = [], [], []
    for image, labels in cases:
        m, _ = sample(labels, True, image)
        m = m == 1
        check(100 < m.sum() < m.size / 2, 'Expected femur label 1')
        masks.append(m)
        if need_mri:
            a, _ = sample(image)
            ix = np.concatenate([rng.choice(np.flatnonzero(v), min(v.sum(), k), replace=False)
                                 for v, k in [(m, 2500), (~m, 12500)]])
            xs.append(features(a)[ix])
            ys.append(m.ravel()[ix])
    check(len(masks) >= 3, 'Need at least three training cases')
    model = None
    if need_mri:
        model = RandomForestClassifier(n_estimators=32, max_depth=16, min_samples_leaf=4,
                                       n_jobs=2, random_state=23)
        model.fit(np.vstack(xs), np.concatenate(ys))
    return np.stack(masks), model


def dice(a, b):
    return float(2 * (a & b).sum() / max(1, a.sum()+b.sum()))


def views(m):
    return m.any(axis=1), m.any(axis=2)


def estimate(prior, ap, lat=None):
    # Nadaraya-Watson regression on projected shape dissimilarity.
    scores = []
    for m in prior:
        front, side = views(m)
        scores.append(dice(ap, front) if lat is None else
                      (dice(ap, front)+dice(lat, side))/2)
    check(max(scores) >= .5, 'Poor projection match. Check crop and axes')
    weights = np.exp((np.array(scores)-max(scores))/.04)
    p = np.average(prior, axis=0, weights=weights)
    p *= ap[:, None, :]
    if lat is not None:
        p *= lat[:, :, None]
    return p, float(max(scores))


def register(p, pairs):
    """Rigid fit from centered MRI coordinates to calibrated biplanar coordinates."""
    check(pairs.ndim == 2 and pairs.shape[1] == 6 and len(pairs) >= 4
          and np.isfinite(pairs).all(), 'Expected >=4 paired landmarks')
    a, b = np.split(pairs, 2, axis=1)
    x, y = a-a.mean(0), b-b.mean(0)
    check(min(np.linalg.matrix_rank(x), np.linalg.matrix_rank(y)) == 3,
          'Require noncoplanar landmarks')
    u, _, vt = np.linalg.svd(x.T @ y)
    if np.linalg.det(u @ vt) < 0:
        u[:, -1] *= -1
    r = (u @ vt).T
    t = b.mean(0)-r @ a.mean(0)
    error = float(np.sqrt(np.mean(np.sum((a @ r.T+t-b)**2, axis=1))))
    check(error <= 4, 'Landmark RMS exceeds 4 mm')
    inv = r.T[::-1, ::-1]
    c = np.full(3, (N-1)/2)
    return ndi.affine_transform(p, inv, c-inv @ (c+t[::-1]/STEP), order=1), error


def clean(p):
    ids, count = ndi.label(p >= .5)
    check(count, 'No predicted femur')
    main = ids == np.bincount(ids.ravel())[1:].argmax()+1
    return ndi.binary_fill_holes(main)


def checked_surface(mask, origin, kind):
    try:
        mesh, report = surface(mask, np.eye(3)*STEP, origin, kind, 'mm RAS', 1)
        report['repair'] = 'none'
    except ValueError as failure:
        if str(failure) != 'Mesh integrity failed':
            raise
        field = ndi.gaussian_filter(mask.astype(float), .55, mode="constant")
        corrected = field >= .5
        delta = int(np.sum(mask != corrected))
        check(delta <= .05 * mask.sum(), 'Repair changes over 5% of selected voxels')
        mesh, report = surface(corrected, np.eye(3)*STEP, origin, kind, 'mm RAS', 1, field)
        report.update(repair='Gaussian sigma 0.55 voxels', repair_voxels=delta)
        mask = corrected
    return mesh, report, mask


def metrics(m, ref):
    def edge(x):
        return x ^ ndi.binary_erosion(x)
    a, b = edge(m), edge(ref)
    check(a.any() and b.any(), 'Missing surface')
    d = np.concatenate([ndi.distance_transform_edt(~a)[b], ndi.distance_transform_edt(~b)[a]])
    return dict(dice=dice(m, ref), pooled_hd95_mm=float(STEP*np.percentile(d, 95)),
                mean_surface_mm=float(STEP*d.mean()))


def read_view(path):
    with Image.open(path) as img:
        a = np.asarray(img.convert('L'))
    check(a.shape == (N, N) and np.array_equal(np.unique(a), [0, 255]),
          'Expected binary 80x80 projection, not a raw radiograph')
    return a[::-1] > 0


def cases(root):
    for d in sorted(root.iterdir()):
        if d.is_dir() and (d/'mask.nii.gz').exists():
            yield volume(d/'mr.nii.gz'), volume(d/'mask.nii.gz')


def run(args):
    check(args.mri or args.ap, 'Supply MRI or AP')
    check(not args.lateral or args.ap, 'Lateral needs AP')
    check(bool(args.landmarks) == bool(args.mri and args.ap)
          and (not args.landmarks or args.lateral), 'Fusion requires both views and landmarks')
    prior, model = train(cases(args.training), bool(args.mri))
    details = {'training_cases': len(prior)}
    origin = np.full(3, -(N-1)*STEP/2)
    prob = None
    kind = 'FEMUR_MRI_RF'
    if args.mri:
        a, origin = sample(volume(args.mri))
        prob = model.predict_proba(features(a))[:, 1].reshape(GRID)
    if args.ap:
        origin = np.full(3, -(N-1)*STEP/2)
        side = read_view(args.lateral) if args.lateral else None
        shape, details['best_training_view_dice'] = estimate(prior, read_view(args.ap), side)
        kind = 'FEMUR_BIPLANAR_ESTIMATE' if args.lateral else 'FEMUR_AP_INFERRED_DEPTH'
        if args.landmarks:
            warped, details['landmark_rms_mm'] = register(prob, np.loadtxt(args.landmarks, delimiter=','))
            prob = (warped + shape)/2
            kind = 'FEMUR_REGISTERED_FUSION'
        else:
            prob = shape
    export_prediction(prob, origin, kind, details, args.output, args.blender,
                      'centered projection' if args.ap else 'MRI RAS')


def export_prediction(prob, origin, kind, details, out, blender, frame):
    mask = clean(prob)
    mesh, report, mask = checked_surface(mask, origin, kind)
    report.update(details, changed_voxels=int(np.sum(mask != (prob >= .5))),
                  frame=frame,
                  uncertainty='Orange = high vote ambiguity, blue = low. Uncalibrated.')
    coords = ((mesh.vertices-origin)/STEP).T[::-1]
    ambiguity = 1-abs(2*prob-1)
    colors = ndi.map_coordinates(ambiguity, coords, order=1, mode='nearest')
    save(mesh, report, out, blender, colors, (mask, ambiguity, origin))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('training', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--blender')
    for key in ('mri', 'ap', 'lateral', 'landmarks'):
        parser.add_argument('--'+key, type=Path)
    run(parser.parse_args())
