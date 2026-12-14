# Tumour X, Y, Z coordinates from an image and its segmentation

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Get the **real-world position of a tumour** (in millimetres, scanner coordinates) from a NIfTI image and
its segmentation mask — for example to report lesion location, compare follow-up scans, or plan
biopsies and radiotherapy.

For every label in the mask the script reports:

| Column | Meaning |
|---|---|
| `Voxels`, `Volume (mm3)` | size of the segmented region |
| `Centroid X/Y/Z` | centre of the region in world coordinates (mm) |
| `Centroid i/j/k` | the same centre in voxel indices |
| `X/Y/Z min`, `X/Y/Z max` | bounding box in world coordinates (mm) |
| `Size i/j/k` | image dimensions in voxels |

Optionally it also lists the world coordinate of **every** tumour voxel (`Voxels` sheet).

Coordinates come from the NIfTI affine, i.e. **RAS+** (x → Right, y → Anterior, z → Superior), the same
convention 3D Slicer shows. ITK-SNAP and DICOM viewers use LPS, where X and Y have the opposite sign.

## Install

```bash
git clone https://github.com/sajadamiri19921400/tumor-xyz-coordinates.git
cd tumor-xyz-coordinates
pip install -r requirements.txt
```

## Usage

One case:

```bash
python tumor_xyz_coordinates.py --image ct.nii.gz --mask ct_seg.nii.gz --output results.xlsx
```

A whole dataset (image and mask files must have the same names):

```bash
python tumor_xyz_coordinates.py --image images/ --mask masks/ --output results.xlsx
```

Only the per-label summary (smaller file):

```bash
python tumor_xyz_coordinates.py --image images/ --mask masks/ --output results.csv --no-voxels
```

If there are more than one million tumour voxels, the voxel list is written to a separate CSV because
Excel cannot hold that many rows.

## Changes from the first upload

- Fixed the reported image size: it was read through SimpleITK's NumPy conversion, which reverses the axis
  order, so width and depth were swapped.
- Added centroid, bounding box and volume per label; multi-label masks are handled label by label.
- Voxel-to-world conversion is vectorised (much faster on large tumours).
- Checks that image and mask have the same shape and geometry.
- Command-line script with folder (batch) mode instead of a notebook with hard-coded paths.

## License

[MIT](LICENSE) © Sajad Amiri
