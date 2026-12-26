"""SKI10 experiment in a dataset-relative frame, never patient coordinates."""
from knee import (np, Path, sitk, argparse, sample, train, features, views, estimate,
                  clean, metrics, export_prediction, checked_surface, json, check)

TRAIN = [89,62,76,77,63,88,75,61,49,100,48,60,74,58,70,64,65,71,59,98]
TEST = [67,73,72,66,99]


def pair(root, i):
    images = []
    for folder, prefix in [('image', 'image'), ('label', 'labels')]:
        im = sitk.ReadImage(str(root/folder/f'{prefix}-{i:03d}.nii'))
        # Sagittal SKI10 arrays: use slice, column and reversed row as x,y,z.
        im = sitk.PermuteAxes(im, [2, 0, 1])
        im.SetDirection(np.diag([-1., -1., -1.]).ravel().tolist())
        im.SetOrigin([0.]*3)
        images.append(im)
    check(images[0].GetSize() == images[1].GetSize() and
          images[0].GetSpacing() == images[1].GetSpacing(), 'Grid mismatch')
    return images


def benchmark(root, demo=None, blender=None):
    prior, rf = train((pair(root, i) for i in TRAIN), True)
    for i in TEST:
        im, labels = pair(root, i)
        a, origin = sample(im)
        ref = sample(labels, True, im)[0] == 1
        ap, lat = views(ref)
        for mode, prediction in [
            ('MRI', rf.predict_proba(features(a))[:, 1].reshape(a.shape)),
            ('AP', estimate(prior, ap)[0]),
            ('BOTH', estimate(prior, ap, lat)[0])
        ]:
            m = clean(prediction)
            row = dict(case=i, mode=mode, **metrics(m, ref))
            try:
                _, info, result = checked_surface(m, origin, mode)
                row.update(metrics(result, ref), repair=info['repair'])
                row['mesh'] = True
            except ValueError:
                row['mesh'] = False
            print(json.dumps(row), flush=True)
            if demo and i == TEST[0] and row['mesh']:
                export_prediction(prediction, origin, 'SKI10_' + mode,
                                  dict(row, training_cases=len(TRAIN)), demo/mode, blender,
                                  'Dataset-relative axes, no patient orientation')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--demo', type=Path)
    p.add_argument('--blender')
    args = p.parse_args()
    benchmark(args.root, args.demo, args.blender)
