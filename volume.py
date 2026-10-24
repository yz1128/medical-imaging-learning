"""Read the synthetic volume and render slices for the local learning API."""
from __future__ import annotations

import io
from pathlib import Path

import nibabel as nib
import numpy as np
from PIL import Image


MISSING = '体模数据未生成，请先运行 .venv\\Scripts\\python.exe make_phantom.py'
AXES = {'axial': 2, 'coronal': 1, 'sagittal': 0}


class PhantomMissing(FileNotFoundError):
    pass


def load(data_dir: Path):
    paths = [data_dir / name for name in ('phantom.nii.gz', 'phantom_mask.nii.gz', 'phantom_pred.nii.gz')]
    if not all(path.is_file() for path in paths):
        raise PhantomMissing(MISSING)
    images = [nib.load(str(path)) for path in paths]
    arrays = [np.asanyarray(image.dataobj) for image in images]
    if any(array.shape != arrays[0].shape for array in arrays[1:]):
        raise ValueError('体模数据形状不一致')
    return images, arrays


def meta(images, arrays):
    image, mask, pred = arrays
    spacing = [round(float(value), 4) for value in images[0].header.get_zooms()[:3]]
    voxel_volume = round(float(np.prod(spacing)), 6)
    expert = mask != 0
    predicted = pred != 0
    lesion_count = int(np.count_nonzero(expert))
    pred_count = int(np.count_nonzero(predicted))
    intersection = int(np.count_nonzero(expert & predicted))
    union = lesion_count + pred_count - intersection
    return {'shape': list(image.shape), 'spacing': spacing,
            'voxel_volume_mm3': voxel_volume, 'lesion_voxels': lesion_count,
            'lesion_volume_ml': round(lesion_count * voxel_volume / 1000, 6),
            'naive_volume_ml': lesion_count / 1000, 'pred_voxels': pred_count,
            'dice': 2 * intersection / (lesion_count + pred_count) if lesion_count + pred_count else 1.0,
            'iou': intersection / union if union else 1.0,
            'axes': list(AXES), 'synthetic': True}


def parse_slice(params, shape):
    def single(name, default):
        values = params.get(name, [default])
        if len(values) != 1:
            raise ValueError(f'{name} 参数无效')
        return values[0]
    axis = single('axis', 'axial')
    if axis not in AXES:
        raise ValueError('axis 参数无效')
    try:
        index = int(single('index', str(shape[AXES[axis]] // 2)))
        ww = float(single('ww', '400'))
        wl = float(single('wl', '40'))
    except ValueError as exc:
        raise ValueError('index、ww 或 wl 参数无效') from exc
    if not 0 <= index < shape[AXES[axis]]:
        raise ValueError('index 超出范围')
    if not np.isfinite(ww) or not 1 <= ww <= 2000 or not np.isfinite(wl) or not -1000 <= wl <= 1000:
        raise ValueError('窗宽或窗位超出范围')
    overlay = single('overlay', 'none')
    if overlay not in ('none', 'mask', 'pred'):
        raise ValueError('overlay 参数无效')
    return axis, index, ww, wl, overlay


def render(arrays, axis, index, ww, wl, overlay):
    dimension = AXES[axis]
    pixels = np.take(arrays[0], index, axis=dimension).T
    gray = np.uint8(np.clip((pixels - (wl - ww / 2)) * 255 / ww, 0, 255))
    rgb = np.repeat(gray[:, :, None], 3, axis=2)
    if overlay != 'none':
        mask = np.take(arrays[1 if overlay == 'mask' else 2], index, axis=dimension).T != 0
        color = np.array((0, 240, 235) if overlay == 'mask' else (255, 75, 170))
        rgb[mask] = np.uint8(0.42 * rgb[mask] + 0.58 * color)
    output = io.BytesIO()
    Image.fromarray(rgb, 'RGB').save(output, format='PNG')
    return output.getvalue()
