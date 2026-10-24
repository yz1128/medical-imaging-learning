"""从 TCIA NSCLC-Radiomics 分卷 zip 里直接取一例，转成 NIfTI（不解压整个压缩包）。

用法:
    python tcia_to_nifti.py LUNG1-001 [--zip-dir C:/Users/Yanz/Downloads] [--out E:/datasets/NSCLC-Radiomics]

输出:
    <out>/<patient>/ct.nii.gz        CT 体数据（int16，HU）
    <out>/<patient>/rt_<ROI>.nii.gz  RTSTRUCT 轮廓栅格化后的掩膜（uint8）
    <out>/<patient>/meta.json        几何与体积统计

不做重采样、不做方向翻转以外的任何预处理；切片按 ImagePositionPatient 在层法向上的投影排序。
"""
import argparse
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image, ImageDraw


class SpanFile(io.RawIOBase):
    """把 zip 分卷当成一个连续文件读，避免先合并或解压。"""

    def __init__(self, paths):
        self.paths = paths
        self.sizes = [os.path.getsize(p) for p in paths]
        self.offsets, acc = [], 0
        for s in self.sizes:
            self.offsets.append(acc)
            acc += s
        self.total = acc
        self.files = [open(p, "rb") for p in paths]
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        if whence == 0:
            self.pos = off
        elif whence == 1:
            self.pos += off
        else:
            self.pos = self.total + off
        self.pos = max(0, min(self.pos, self.total))
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.total - self.pos
        n = min(n, self.total - self.pos)
        if n <= 0:
            return b""
        out = []
        while n > 0:
            idx = max(i for i, o in enumerate(self.offsets) if o <= self.pos)
            f = self.files[idx]
            f.seek(self.pos - self.offsets[idx])
            chunk = f.read(n)
            if not chunk:
                break
            out.append(chunk)
            self.pos += len(chunk)
            n -= len(chunk)
        return b"".join(out)


def open_archive(zip_dir, stem="NSCLC"):
    parts = sorted(Path(zip_dir).glob(f"{stem}.zip.*"))
    if not parts:
        single = Path(zip_dir) / f"{stem}.zip"
        if single.exists():
            return zipfile.ZipFile(single)
        raise SystemExit(f"没找到 {stem}.zip* 于 {zip_dir}")
    if len(parts) == 1:
        return zipfile.ZipFile(parts[0])
    return zipfile.ZipFile(SpanFile([str(p) for p in parts]))


def read_ct(zf, patient):
    """返回 (volume_hu, affine, spacing, 每层原始文件名列表)。"""
    names = [n for n in zf.namelist() if n.startswith(f"{patient}/") and n.lower().endswith(".dcm")]
    slices = []
    rtstruct = None
    for n in names:
        ds = pydicom.dcmread(io.BytesIO(zf.read(n)), force=True)
        if ds.Modality == "CT":
            slices.append((n, ds))
        elif ds.Modality == "RTSTRUCT" and rtstruct is None:
            rtstruct = ds
    if not slices:
        raise SystemExit(f"{patient}: 没找到 CT 序列")

    iop = np.array(slices[0][1].ImageOrientationPatient, dtype=float)
    dr, dc = iop[:3], iop[3:]
    normal = np.cross(dr, dc)

    def key(item):
        return float(np.dot(np.array(item[1].ImagePositionPatient, dtype=float), normal))

    slices.sort(key=key)

    rows = int(slices[0][1].Rows)
    cols = int(slices[0][1].Columns)
    volume = np.empty((rows, cols, len(slices)), dtype=np.int16)
    positions = []
    for k, (name, ds) in enumerate(slices):
        arr = ds.pixel_array.astype(np.float32)
        slope = float(getattr(ds, "RescaleSlope", 1) or 1)
        intercept = float(getattr(ds, "RescaleIntercept", 0) or 0)
        volume[:, :, k] = np.round(arr * slope + intercept).astype(np.int16)
        positions.append(np.array(ds.ImagePositionPatient, dtype=float))

    ps = [float(x) for x in slices[0][1].PixelSpacing]  # [row spacing, col spacing] mm
    zs = [float(np.dot(positions[i + 1] - positions[i], normal)) for i in range(len(positions) - 1)]
    dz = float(np.median(zs)) if zs else float(getattr(slices[0][1], "SliceThickness", 1.0))

    affine = np.eye(4)
    affine[:3, 0] = dc * ps[0]   # 轴0 = 行索引，沿列方向余弦 dc
    affine[:3, 1] = dr * ps[1]   # 轴1 = 列索引，沿行方向余弦 dr
    affine[:3, 2] = normal * dz
    affine[:3, 3] = positions[0]
    # DICOM 是 LPS，NIfTI 是 RAS
    affine = np.diag([-1.0, -1.0, 1.0, 1.0]) @ affine

    return volume, affine, (ps[1], ps[0], dz), [n for n, _ in slices], rtstruct, slices


def rasterize_rtstruct(rtstruct, slices, affine, shape):
    """把 RTSTRUCT 的闭合轮廓按层填成掩膜。返回 {ROIName: mask}。"""
    roi_names = {int(r.ROINumber): str(r.ROIName) for r in rtstruct.StructureSetROISequence}
    # 每层 z 值 -> 层索引
    ipp = np.array([np.array(s.ImagePositionPatient, dtype=float) for s in slices])
    iop = np.array(slices[0].ImageOrientationPatient, dtype=float)
    normal = np.cross(iop[:3], iop[3:])
    zvals = ipp @ normal

    inv = np.linalg.inv(affine)
    masks = {}
    for roi_contour in getattr(rtstruct, "ROIContourSequence", []):
        num = int(roi_contour.ReferencedROINumber)
        name = roi_names.get(num, str(num))
        mask = np.zeros(shape, dtype=np.uint8)
        for contour in getattr(roi_contour, "ContourSequence", []):
            pts = np.array(contour.ContourData, dtype=float).reshape(-1, 3)
            if len(pts) < 3:
                continue
            z = float(np.dot(pts[0], normal))
            k = int(np.argmin(np.abs(zvals - z)))
            if abs(zvals[k] - z) > 2.0:
                continue
            # RTSTRUCT 轮廓是 DICOM LPS 坐标，affine 已翻到 RAS，先把 in-plane 两轴取反
            pts_ras = pts.copy()
            pts_ras[:, 0] *= -1.0
            pts_ras[:, 1] *= -1.0
            vox = (inv @ np.c_[pts_ras, np.ones(len(pts_ras))].T).T[:, :3]
            img = Image.fromarray(mask[:, :, k])
            ImageDraw.Draw(img).polygon([(float(p[1]), float(p[0])) for p in vox], outline=1, fill=1)
            mask[:, :, k] = np.array(img)
        if mask.any():
            masks[name] = mask
    return masks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("patient")
    ap.add_argument("--zip-dir", default=r"C:/Users/Yanz/Downloads")
    ap.add_argument("--out", default=r"E:/datasets/NSCLC-Radiomics")
    args = ap.parse_args()

    import nibabel as nib

    zf = open_archive(args.zip_dir)
    vol, affine, spacing, filenames, rtstruct, slices = read_ct(zf, args.patient)
    out_dir = Path(args.out) / args.patient
    out_dir.mkdir(parents=True, exist_ok=True)

    nib.save(nib.Nifti1Image(vol, affine), str(out_dir / "ct.nii.gz"))

    report = {
        "patient": args.patient,
        "shape": list(vol.shape),
        "spacing_mm": [round(float(x), 4) for x in spacing],
        "voxel_volume_mm3": round(float(np.prod(spacing)), 4),
        "hu_min": int(vol.min()),
        "hu_max": int(vol.max()),
        "slices": len(filenames),
        "rois": {},
    }

    if rtstruct is not None:
        masks = rasterize_rtstruct(rtstruct, [s for _, s in slices], affine, vol.shape)
        for name, mask in masks.items():
            safe = name.replace("/", "_").replace(" ", "_")
            nib.save(nib.Nifti1Image(mask, affine), str(out_dir / f"rt_{safe}.nii.gz"))
            n = int(mask.sum())
            inside = vol[mask > 0]
            report["rois"][name] = {
                "voxels": n,
                "volume_ml": round(n * float(np.prod(spacing)) / 1000.0, 3),
                "hu_mean_in_mask": round(float(inside.mean()), 1) if n else None,
            }

    (out_dir / "meta.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
