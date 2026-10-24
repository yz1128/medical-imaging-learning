"""Load local teaching volumes and render their CT slices."""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re

import nibabel as nib
import numpy as np
from PIL import Image

MISSING = '体模数据未生成，请先运行 .venv\\Scripts\\python.exe make_phantom.py'
AXES = {'axial': 2, 'coronal': 0, 'sagittal': 1}
SOURCE = 'TCIA NSCLC-Radiomics (Lung1)'
ROI_COLORS = {'GTV-1': '#ff5064', 'Lung-Left': '#28d7c5',
              'Lung-Right': '#ffca63', 'Spinal-Cord': '#8e9cff'}


class PhantomMissing(FileNotFoundError):
    pass


class VolumeMissing(FileNotFoundError):
    pass


@dataclass(frozen=True)
class DatasetSource:
    id: str
    label: str
    synthetic: bool
    path: Path

    def listing(self):
        return {'id': self.id, 'label': self.label, 'synthetic': self.synthetic}


def sources(data_dir: Path, volume_dir: Path):
    root = volume_dir.resolve()
    found = [DatasetSource('phantom', '程序生成的体模', True, data_dir.resolve())]
    if root.is_dir():
        # The default points at one case; overrides may point at its parent.
        is_case = ((root / 'ct.nii.gz').is_file() or (root / 'meta.json').is_file()
                   or any(root.glob('rt_*.nii.gz')))
        candidates = [root] if is_case else root.iterdir()
        for candidate in candidates:
            if not candidate.is_dir() or candidate.name == 'phantom':
                continue
            resolved = candidate.resolve()
            if not resolved.is_relative_to(root) or '..' in candidate.name:
                continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', candidate.name):
                continue
            found.append(DatasetSource(candidate.name, candidate.name, False, resolved))
    return [found[0], *sorted(found[1:], key=lambda item: item.id)]


def select(case: str, data_dir: Path, volume_dir: Path):
    if '..' in case or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', case):
        raise ValueError('case 参数无效')
    if case == 'phantom':
        return DatasetSource('phantom', '程序生成的体模', True, data_dir.resolve())
    root = volume_dir.resolve()
    if root.is_dir():
        is_case = ((root / 'ct.nii.gz').is_file() or (root / 'meta.json').is_file()
                   or any(root.glob('rt_*.nii.gz')))
        if is_case and root.name != case:
            raise KeyError(case)
        candidate = root if is_case and root.name == case else root / case
        resolved = candidate.resolve()
        if (candidate.is_dir() and resolved.is_relative_to(root)
                and candidate.name == case and (candidate == root or resolved != root)):
            return DatasetSource(case, case, False, resolved)
    raise KeyError(case)


@lru_cache(maxsize=2)
def load(source: DatasetSource):
    if source.synthetic:
        paths = [source.path / name for name in
                 ('phantom.nii.gz', 'phantom_mask.nii.gz', 'phantom_pred.nii.gz')]
        if not all(path.is_file() for path in paths):
            raise PhantomMissing(MISSING)
        names = ('mask', 'pred')
    else:
        paths = [source.path / 'ct.nii.gz', *sorted(source.path.glob('rt_*.nii.gz'))]
        if not paths[0].is_file() or len(paths) == 1:
            raise VolumeMissing(f'病例 {source.id} 的 CT 或 ROI 数据文件缺失')
        names = tuple(path.name[3:-7] for path in paths[1:])
    images = [nib.load(str(path)) for path in paths]
    arrays = [np.asanyarray(image.dataobj) for image in images]
    if any(array.shape != arrays[0].shape for array in arrays[1:]):
        raise ValueError('体数据与掩膜形状不一致')
    return images, arrays, names


def meta(source: DatasetSource, images, arrays, names):
    image = arrays[0]
    raw_spacing = images[0].header.get_zooms()[:3]
    spacing = [round(float(value), 4) for value in raw_spacing]
    exact_voxel_volume = float(np.prod(raw_spacing))
    voxel_volume = round(exact_voxel_volume, 6)
    result = {'shape': list(image.shape), 'spacing': spacing,
              'voxel_volume_mm3': voxel_volume, 'axes': list(AXES),
              'case': source.id, 'label': source.label,
              'synthetic': source.synthetic,
              'source': '程序生成' if source.synthetic else SOURCE,
              'rois': []}
    if source.synthetic:
        expert = arrays[1] != 0
        predicted = arrays[2] != 0
        lesion_count = int(np.count_nonzero(expert))
        pred_count = int(np.count_nonzero(predicted))
        intersection = int(np.count_nonzero(expert & predicted))
        union = lesion_count + pred_count - intersection
        result.update(lesion_voxels=lesion_count,
                      lesion_volume_ml=round(lesion_count * exact_voxel_volume / 1000, 6),
                      naive_volume_ml=lesion_count / 1000, pred_voxels=pred_count,
                      dice=2 * intersection / (lesion_count + pred_count)
                      if lesion_count + pred_count else 1.0,
                      iou=intersection / union if union else 1.0)
    else:
        for name, array in zip(names, arrays[1:]):
            count = int(np.count_nonzero(array))
            result['rois'].append({'name': name, 'voxels': count,
                                   'volume_ml': round(count * exact_voxel_volume / 1000, 6),
                                   'naive_ml': count / 1000,
                                   'color': ROI_COLORS.get(name, '#ff5064')})
    return result


def parse_slice(params, shape, source: DatasetSource, names):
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
    allowed = ('none', 'mask', 'pred') if source.synthetic else ('none', *(f'roi:{name}' for name in names))
    if overlay not in allowed:
        raise ValueError('overlay 参数无效')
    return axis, index, ww, wl, overlay


def render(arrays, names, axis, index, ww, wl, overlay):
    dimension = AXES[axis]
    selector = tuple(index if current == dimension else slice(None) for current in range(3))
    pixels = arrays[0][selector].T
    gray = np.uint8(np.clip((pixels - (wl - ww / 2)) * 255 / ww, 0, 255))
    rgb = np.repeat(gray[:, :, None], 3, axis=2)
    if overlay != 'none':
        if overlay.startswith('roi:'):
            name = overlay[4:]
            mask = arrays[names.index(name) + 1][selector].T != 0
            color = ROI_COLORS.get(name, '#ff5064')
            color = np.array(tuple(bytes.fromhex(color[1:])))
        else:
            mask = arrays[1 if overlay == 'mask' else 2][selector].T != 0
            color = np.array((0, 240, 235) if overlay == 'mask' else (255, 75, 170))
        rgb[mask] = np.uint8(0.42 * rgb[mask] + 0.58 * color)
    output = io.BytesIO()
    Image.fromarray(rgb, 'RGB').save(output, format='PNG')
    return output.getvalue()
