#!/usr/bin/env python3
"""Extract real-world (scanner) X, Y, Z coordinates of a tumour from an image and its segmentation.

For every label in the mask the script reports the voxel count, volume (mm^3), centroid and
bounding box in world coordinates (millimetres, RAS+ as defined by the NIfTI affine — the same
convention 3D Slicer uses). Optionally it also lists the world coordinate of every tumour voxel.

Examples
--------
Single case:
    python tumor_xyz_coordinates.py --image ct.nii.gz --mask ct_seg.nii.gz --output results.xlsx

A whole folder (image and mask files must have the same file names):
    python tumor_xyz_coordinates.py --image images/ --mask masks/ --output results.xlsx
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

EXCEL_MAX_ROWS = 1_000_000
NIFTI_EXTENSIONS = (".nii", ".nii.gz")


def voxel_to_world(ijk, affine):
    """Map an (N, 3) array of voxel indices to world coordinates with a 4x4 affine."""
    ijk = np.asarray(ijk, dtype=float)
    return ijk @ affine[:3, :3].T + affine[:3, 3]


def summarise_mask(mask, affine, image_name, image_shape=None):
    """Return (summary rows, voxel table) for every non-zero label in the mask."""
    voxel_volume = abs(np.linalg.det(affine[:3, :3]))
    summary, voxel_tables = [], []
    for label in np.unique(mask[mask > 0]):
        ijk = np.argwhere(mask == label)
        xyz = voxel_to_world(ijk, affine)
        centroid_ijk = ijk.mean(axis=0)
        row = {
            "Image": image_name,
            "Label": int(label) if float(label).is_integer() else float(label),
            "Voxels": len(ijk),
            "Volume (mm3)": round(len(ijk) * voxel_volume, 3),
            "Centroid X": xyz[:, 0].mean(), "Centroid Y": xyz[:, 1].mean(), "Centroid Z": xyz[:, 2].mean(),
            "Centroid i": centroid_ijk[0], "Centroid j": centroid_ijk[1], "Centroid k": centroid_ijk[2],
            "X min": xyz[:, 0].min(), "X max": xyz[:, 0].max(),
            "Y min": xyz[:, 1].min(), "Y max": xyz[:, 1].max(),
            "Z min": xyz[:, 2].min(), "Z max": xyz[:, 2].max(),
        }
        if image_shape is not None:
            row.update({"Size i": image_shape[0], "Size j": image_shape[1], "Size k": image_shape[2]})
        summary.append(row)
        voxel_tables.append(pd.DataFrame({
            "Image": image_name, "Label": row["Label"],
            "i": ijk[:, 0], "j": ijk[:, 1], "k": ijk[:, 2],
            "X": xyz[:, 0], "Y": xyz[:, 1], "Z": xyz[:, 2],
        }))
    voxels = pd.concat(voxel_tables, ignore_index=True) if voxel_tables else pd.DataFrame()
    return summary, voxels


def load_nifti(path):
    import nibabel as nib  # imported here so the helpers above work without nibabel
    img = nib.load(path)
    return np.asanyarray(img.dataobj), img.affine


def process_case(image_path, mask_path):
    image, image_affine = load_nifti(image_path)
    mask, mask_affine = load_nifti(mask_path)
    name = os.path.basename(image_path)
    if image.shape[:3] != mask.shape[:3]:
        raise ValueError(f"{name}: image shape {image.shape} and mask shape {mask.shape} differ")
    if not np.allclose(image_affine, mask_affine, atol=1e-3):
        print(f"warning: {name}: image and mask affines differ; using the mask's affine", file=sys.stderr)
    mask = np.rint(mask[..., 0] if mask.ndim == 4 else mask).astype(np.int32)
    return summarise_mask(mask, mask_affine, name, image.shape[:3])


def find_pairs(image_arg, mask_arg):
    if os.path.isfile(image_arg):
        return [(image_arg, mask_arg)]
    pairs = []
    for fname in sorted(os.listdir(image_arg)):
        if fname.endswith(NIFTI_EXTENSIONS):
            mask_path = os.path.join(mask_arg, fname)
            if os.path.exists(mask_path):
                pairs.append((os.path.join(image_arg, fname), mask_path))
            else:
                print(f"warning: no mask for {fname}, skipped", file=sys.stderr)
    return pairs


def write_results(summary, voxels, output, include_voxels=True):
    out_dir = os.path.dirname(os.path.abspath(output))
    os.makedirs(out_dir, exist_ok=True)
    summary_df = pd.DataFrame(summary)
    if output.lower().endswith(".csv"):
        summary_df.to_csv(output, index=False)
        if include_voxels and not voxels.empty:
            voxels.to_csv(output[:-4] + "_voxels.csv", index=False)
        return
    voxels_to_csv = include_voxels and len(voxels) > EXCEL_MAX_ROWS
    with pd.ExcelWriter(output) as writer:
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        if include_voxels and not voxels_to_csv and not voxels.empty:
            voxels.to_excel(writer, sheet_name="Voxels", index=False)
    if voxels_to_csv:
        csv_path = os.path.splitext(output)[0] + "_voxels.csv"
        voxels.to_csv(csv_path, index=False)
        print(f"{len(voxels):,} voxels is too many for Excel; written to {csv_path}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--image", required=True, help="image file (.nii/.nii.gz) or folder of images")
    p.add_argument("--mask", required=True, help="segmentation file or folder (same file names as the images)")
    p.add_argument("--output", required=True, help="output .xlsx or .csv file")
    p.add_argument("--no-voxels", action="store_true", help="only write the per-label summary")
    args = p.parse_args(argv)

    all_summary, all_voxels = [], []
    for image_path, mask_path in find_pairs(args.image, args.mask):
        try:
            summary, voxels = process_case(image_path, mask_path)
        except Exception as exc:  # keep going with the other cases
            print(f"error: {image_path}: {exc}", file=sys.stderr)
            continue
        all_summary += summary
        all_voxels.append(voxels)
        print(f"{os.path.basename(image_path)}: {len(summary)} label(s)")
    if not all_summary:
        sys.exit("No tumour voxels found.")
    voxels = pd.concat(all_voxels, ignore_index=True)
    write_results(all_summary, voxels, args.output, include_voxels=not args.no_voxels)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
