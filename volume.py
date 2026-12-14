"""Load local teaching volumes and render their CT slices."""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from pathlib import Path
import re

MISSING = '体模数据未生成，请先运行 .venv\\Scripts\\python.exe make_phantom.py'
# Canonical RAS+ array axes: 0=R, 1=A, 2=S.  Each plane tuple is
# (fixed slice axis, display row axis, display column axis).
AXES = {'axial': 2, 'coronal': 1, 'sagittal': 0}
PLANES = {'axial': (2, 1, 0), 'coronal': (1, 2, 0), 'sagittal': (0, 2, 1)}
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
    import nibabel as nib
    import numpy as np
    from nibabel.orientations import OrientationError

    try:
        images = [nib.as_closest_canonical(nib.load(str(path)), enforce_diag=True) for path in paths]
    except OrientationError as exc:
        raise ValueError('体数据方向不是轴对齐（可能存在斜切），暂不支持') from exc
    arrays = [np.asanyarray(image.dataobj) for image in images]
    if any(array.shape != arrays[0].shape for array in arrays[1:]):
        raise ValueError('体数据与掩膜形状不一致')
    for name, image in zip(names, images[1:]):
        if not np.allclose(image.affine, images[0].affine, rtol=0.0, atol=1e-3):
            raise ValueError(f'掩膜 {name} 与 CT 的 affine 不一致，无法保证对齐')
        if nib.aff2axcodes(image.affine) != ('R', 'A', 'S'):
            raise ValueError(f'掩膜 {name} 的方向不是 RAS，无法保证对齐')
    return images, arrays, names


def voxel_spacing(image):
    """Physical spacing in canonical RAS axis order, from the affine."""
    import numpy as np

    return tuple(float(value) for value in np.linalg.norm(image.affine[:3, :3], axis=0))


def meta(source: DatasetSource, images, arrays, names):
    import nibabel as nib
    import numpy as np

    image = arrays[0]
    spacing = [round(float(value), 4) for value in voxel_spacing(images[0])]
    exact_voxel_volume = float(abs(np.linalg.det(images[0].affine[:3, :3])))
    voxel_volume = round(exact_voxel_volume, 6)
    shape = list(image.shape)
    planes = {}
    for name, (_, row_axis, col_axis) in PLANES.items():
        row_mm, col_mm = spacing[row_axis], spacing[col_axis]
        planes[name] = {
            'spacing_mm': [row_mm, col_mm],
            'aspect': (shape[col_axis] * col_mm) / (shape[row_axis] * row_mm),
        }
    result = {'shape': shape, 'spacing': spacing,
              'voxel_volume_mm3': voxel_volume,
              'axes': dict(AXES), 'axcodes': list(nib.aff2axcodes(images[0].affine)),
              'planes': planes,
              'case': source.id, 'label': source.label,
              'synthetic': source.synthetic,
              'source': '程序生成' if source.synthetic else SOURCE,
              'rois': []}
    if source.synthetic:
        expert = arrays[1] != 0
        predicted = arrays[2] != 0
        lesion_count = int(np.count_nonzero(expert))
        pred_count = int(np.count_nonzero(predicted))
        expert &= predicted
        intersection = int(np.count_nonzero(expert))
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
    if not isfinite(ww) or not 1 <= ww <= 2000 or not isfinite(wl) or not -1000 <= wl <= 1000:
        raise ValueError('窗宽或窗位超出范围')
    overlay = single('overlay', 'none')
    allowed = ('none', 'mask', 'pred') if source.synthetic else ('none', *(f'roi:{name}' for name in names))
    if overlay not in allowed:
        raise ValueError('overlay 参数无效')
    return axis, index, ww, wl, overlay


def slice_plane(array, axis, index):
    """Return one canonical 2D slice in display orientation.

    On RAS+ arrays the transpose plus the 180-degree in-plane rotation gives
    the radiological convention for all three planes: axial anterior-top,
    coronal/sagittal superior-top, patient-right on the viewer's left.
    """
    fixed = AXES[axis]
    selector = tuple(index if current == fixed else slice(None) for current in range(3))
    return array[selector].T[::-1, ::-1]


def _window_pixels(pixels, ww, wl):
    import numpy as np

    values = pixels - (wl - ww / 2)
    values *= 255
    values /= ww
    np.clip(values, 0, 255, out=values)
    return values.astype(np.uint8)


def render(arrays, names, axis, index, ww, wl, overlay, spacing):
    import numpy as np
    from PIL import Image

    gray = Image.fromarray(_window_pixels(slice_plane(arrays[0], axis, index), ww, wl))
    image = gray.convert('RGB')
    if overlay != 'none':
        if overlay.startswith('roi:'):
            name = overlay[4:]
            mask = slice_plane(arrays[names.index(name) + 1], axis, index) != 0
            color = ROI_COLORS.get(name, '#ff5064')
            color = np.array(tuple(bytes.fromhex(color[1:])))
        else:
            mask = slice_plane(arrays[1 if overlay == 'mask' else 2], axis, index) != 0
            color = np.array((0, 240, 235) if overlay == 'mask' else (255, 75, 170))
        palette = np.uint8(0.42 * np.arange(256)[:, None] + 0.58 * color)
        gray.putpalette(palette.tobytes())
        image.paste(gray, mask=Image.fromarray(mask))
    cols, rows = image.size
    row_mm, col_mm = spacing[PLANES[axis][1]], spacing[PLANES[axis][2]]
    unit = min(row_mm, col_mm)
    target = (max(1, round(cols * col_mm / unit)), max(1, round(rows * row_mm / unit)))
    if target != image.size:
        image = image.resize(target, Image.Resampling.NEAREST)
    output = io.BytesIO()
    image.save(output, format='PNG')
    return output.getvalue()
