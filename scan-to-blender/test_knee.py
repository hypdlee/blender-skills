import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image
import SimpleITK as sitk
from knee import GRID, views, estimate, register, clean, metrics, read_view


def demo(root):
    z,y,x = np.indices(GRID)
    for i, radius in enumerate([14, 16, 18, 17]):
        m = ((x-39)/radius)**2+((y-38)/12)**2+((z-49)/20)**2 < 1
        path = root/'train'/str(i) if i < 3 else root/'test'
        path.mkdir(parents=True)
        for key, arr in [('mask', m.astype('uint8')), ('mr', m.astype('float32')*10+1)]:
            im = sitk.GetImageFromArray(arr)
            im.SetSpacing([2.]*3)
            im.SetDirection(np.diag([-1.,-1.,1.]).ravel().tolist())
            sitk.WriteImage(im, str(path/(key+'.nii.gz')))
    for name, v in zip(['ap','lat'], views(m)):
        Image.fromarray(v[::-1].astype('uint8')*255).save(root/(name+'.png'))
    p = np.vstack([np.eye(3)*20, np.zeros(3)])
    np.savetxt(root/'pairs.csv', np.hstack([p,p]), delimiter=',')


class TestKnee(unittest.TestCase):
    def test_rigid(self):
        p = np.zeros(GRID)
        p[30,40,50] = 1
        a = np.vstack([np.eye(3)*10, np.zeros(3)])
        b = a @ np.array([[0,1,0],[-1,0,0],[0,0,1]])+[2,0,4]
        warp, err = register(p, np.hstack([a,b]))
        self.assertLess(err, 1e-6)
        self.assertAlmostEqual(warp[32,50,40], 1.)
        with self.assertRaises(ValueError):
            register(p, np.zeros((5,6)))
        b[0] += 100
        with self.assertRaises(ValueError):
            register(p, np.hstack([a,b]))

    def test_biplanar(self):
        m = np.zeros(GRID, bool)
        m[15:65,30:50,20:60] = True
        ap, lat = views(m)
        prior = np.stack([m, np.roll(m, 15, 1), np.roll(m, -15, 1)])
        pred = clean(estimate(prior, ap, lat)[0])
        self.assertEqual(metrics(pred, m)['dice'], 1.)
        with self.assertRaises(ValueError):
            estimate(prior, ~ap)

    def test_reject_grayscale(self):
        with TemporaryDirectory() as d:
            path = Path(d)/'image.png'
            Image.fromarray(np.arange(6400, dtype='uint8').reshape(80,80)).save(path)
            with self.assertRaises(ValueError):
                read_view(path)


if __name__ == '__main__':
    import sys
    demo(Path(sys.argv[1]))
