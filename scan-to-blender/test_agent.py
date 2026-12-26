import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import SimpleITK as s
from agent import build


class Cases(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.a = np.zeros((14, 16, 20), dtype='uint16')
        self.a[2:10, 4:13, 3:17] = 7
        self.im = s.GetImageFromArray(self.a)
        self.im.SetSpacing((1., 2., 3.))
        self.im.SetOrigin((10, 20, 30))
        self.path = self.root / 'sample.nii.gz'
        s.WriteImage(self.im, str(self.path))

    def test_geometry(self):
        mesh, info = build(self.path)
        np.testing.assert_allclose(mesh.bounds, [[-26.5,-45,34.5],[-12.5,-27,58.5]])
        self.assertFalse(info['boundary_capped'])
        self.assertTrue(mesh.is_volume)

    def test_labels(self):
        with self.assertRaises(ValueError):
            build(self.path, 'mask')
        with self.assertRaises(ValueError):
            build(self.path, 'mask', 4)
        self.assertEqual(build(self.path, 'mask', 7)[1]['label'], 7)

    def test_projection(self):
        path = self.root / 'image.png'
        Image.fromarray(self.a[3]).save(path)
        self.assertEqual(build(path)[1]['units'], 'arbitrary')
        Image.fromarray(self.a[0]).save(path)
        with self.assertRaises(ValueError):
            build(path)

    def test_series(self):
        for i in range(14):
            sl = self.im[:, :, i]
            for k, v in {'0008|0060':'MR','0020|000e':'2.25.12345678',
                         '0020|000d':'2.25.12345679','0020|0037':r'1\0\0\0\1\0',
                         '0020|0032':f'10\\20\\{30+i*3}'}.items():
                sl.SetMetaData(k, v)
            writer = s.ImageFileWriter()
            writer.KeepOriginalImageUIDOn()
            writer.SetFileName(str(self.root / f'{i}.dcm'))
            writer.Execute(sl)
        np.testing.assert_allclose(build(self.root)[0].bounds, build(self.path)[0].bounds)
