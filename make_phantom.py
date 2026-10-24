"""Generate deterministic synthetic NIfTI teaching volumes; no patient data."""
from __future__ import annotations

import gzip
import io
from pathlib import Path

import nibabel as nib
import numpy as np


ROOT = Path(__file__).resolve().parent
SHAPE = (128, 128, 60)
SPACING = (0.7, 0.7, 5.0)


def ellipsoid(grid, center, radii):
    return sum(((axis - point) / radius) ** 2 for axis, point, radius in zip(grid, center, radii)) <= 1


def write_nifti(path, array, affine):
    image = nib.Nifti1Image(array, affine)
    image.header.set_zooms(SPACING)
    image.header['descrip'] = b'Synthetic phantom - no patient data'
    with path.open('wb') as output, gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as compressed:
        compressed.write(image.to_bytes())


def main():
    rng = np.random.default_rng(20261024)
    x, y, z = np.ogrid[:SHAPE[0], :SHAPE[1], :SHAPE[2]]
    grid = (x, y, z)
    torso = ellipsoid(grid, (64, 64, 30), (51, 44, 27 / 2.5))
    organ = ellipsoid(grid, (80, 61, 31), (22, 17, 13 / 2.5))
    lesion = ellipsoid(grid, (83, 63, 32), (12, 10, 7 / 2.5))
    pred = ellipsoid(grid, (86, 63, 32), (12, 10, 7 / 2.5))
    noise = rng.normal(0, 8, SHAPE)
    volume = np.full(SHAPE, -900.0) + noise
    volume[torso] = 35 + noise[torso]
    volume[organ] = 100 + noise[organ]
    volume[lesion] = 175 + noise[lesion]
    affine = np.diag((*SPACING, 1.0))
    output = ROOT / 'data'
    output.mkdir(exist_ok=True)
    write_nifti(output / 'phantom.nii.gz', volume.astype(np.int16), affine)
    write_nifti(output / 'phantom_mask.nii.gz', lesion.astype(np.uint8), affine)
    write_nifti(output / 'phantom_pred.nii.gz', pred.astype(np.uint8), affine)
    count = int(lesion.sum())
    pred_count = int(pred.sum())
    intersection = int((lesion & pred).sum())
    dice = 2 * intersection / (count + pred_count)
    iou = intersection / (count + pred_count - intersection)
    print(f'shape={SHAPE} spacing={SPACING} lesion_voxels={count} '
          f'volume_ml={count * np.prod(SPACING) / 1000:.6f} '
          f'naive_volume_ml={count / 1000:.6f} dice={dice:.6f} iou={iou:.6f}')


if __name__ == '__main__':
    main()
