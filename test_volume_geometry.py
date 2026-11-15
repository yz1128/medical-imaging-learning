import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import nibabel as nib
import numpy as np
from PIL import Image

import volume

ROOT = Path(__file__).resolve().parent


class PhantomGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = volume.DatasetSource('phantom', '程序生成的体模', True, ROOT / 'data')
        cls.images, cls.arrays, cls.names = volume.load(cls.source)
        cls.meta = volume.meta(cls.source, cls.images, cls.arrays, cls.names)

    @classmethod
    def tearDownClass(cls):
        volume.load.cache_clear()

    def test_meta_uses_canonical_ras_geometry(self):
        self.assertEqual(self.meta['shape'], [128, 128, 60])
        self.assertEqual(self.meta['spacing'], [0.7, 0.7, 5.0])
        self.assertEqual(self.meta['axcodes'], ['R', 'A', 'S'])
        self.assertEqual(self.meta['axes'], {'axial': 2, 'coronal': 1, 'sagittal': 0})
        self.assertAlmostEqual(self.meta['planes']['axial']['aspect'], 1.0, places=6)
        self.assertAlmostEqual(self.meta['planes']['coronal']['aspect'], 0.298667, places=5)
        self.assertAlmostEqual(self.meta['planes']['sagittal']['aspect'], 0.298667, places=5)

    def test_slice_plane_marker_positions(self):
        data = np.zeros((4, 5, 6), dtype=np.uint8)
        data[1, 2, 3] = 1
        for axis in ('axial', 'coronal', 'sagittal'):
            fixed = volume.AXES[axis]
            if axis == 'axial':
                index = 3
            elif axis == 'coronal':
                index = 2
            else:
                index = 1
            plane = volume.slice_plane(data, axis, index)
            self.assertEqual(np.argwhere(plane == 1).tolist(), [[2, 2]], axis)

    def test_render_uses_physical_aspect(self):
        spacing = volume.voxel_spacing(self.images[0])
        expected = {'axial': (128, 128), 'coronal': (128, 429), 'sagittal': (128, 429)}
        for axis, size in expected.items():
            png = volume.render(self.arrays, self.names, axis, 30, 400, 40, 'none', spacing)
            with Image.open(BytesIO(png)) as image:
                self.assertEqual(image.size, size, axis)
        png = volume.render(self.arrays, self.names, 'coronal', 30, 400, 40, 'mask', spacing)
        with Image.open(BytesIO(png)) as image:
            self.assertEqual(image.size, (128, 429))


class AffineValidationTests(unittest.TestCase):
    def tearDown(self):
        volume.load.cache_clear()

    def make_case(self, root, mask_affine=None, ct_affine=None):
        case = Path(root) / 'CASE'
        case.mkdir()
        shape = (8, 8, 4)
        ct_affine = np.diag([1.0, 1.0, 2.0, 1.0]) if ct_affine is None else ct_affine
        mask_affine = ct_affine if mask_affine is None else mask_affine
        nib.save(nib.Nifti1Image(np.zeros(shape, dtype=np.int16), ct_affine), str(case / 'ct.nii.gz'))
        nib.save(nib.Nifti1Image(np.zeros(shape, dtype=np.uint8), mask_affine), str(case / 'rt_GTV-1.nii.gz'))
        return volume.DatasetSource('CASE', 'CASE', False, case)

    def test_rejects_mask_with_different_affine(self):
        with tempfile.TemporaryDirectory() as tmp:
            shifted = np.diag([1.0, 1.0, 2.0, 1.0])
            shifted[0, 3] = 1.0
            source = self.make_case(tmp, mask_affine=shifted)
            with self.assertRaisesRegex(ValueError, 'affine 不一致'):
                volume.load(source)

    def test_rejects_oblique_affine(self):
        with tempfile.TemporaryDirectory() as tmp:
            oblique = np.array([[1.0, 0.2, 0.0, 0.0],
                                [0.0, 1.0, 0.0, 0.0],
                                [0.0, 0.0, 2.0, 0.0],
                                [0.0, 0.0, 0.0, 1.0]])
            source = self.make_case(tmp, ct_affine=oblique)
            with self.assertRaisesRegex(ValueError, '斜切'):
                volume.load(source)

    def test_rejects_shape_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.make_case(tmp)
            nib.save(nib.Nifti1Image(np.zeros((8, 8, 5), dtype=np.uint8),
                                     np.diag([1.0, 1.0, 2.0, 1.0])),
                     str(source.path / 'rt_GTV-1.nii.gz'))
            with self.assertRaisesRegex(ValueError, '形状不一致'):
                volume.load(source)


if __name__ == '__main__':
    unittest.main()
