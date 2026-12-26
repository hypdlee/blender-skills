"""Local research visualization. No diagnostic or fabrication use."""
import argparse
import json
import subprocess
from pathlib import Path
import numpy as np
import SimpleITK as sitk
import trimesh
from PIL import Image
from scipy import ndimage as ndi
from skimage.filters import threshold_otsu
from skimage.measure import marching_cubes


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def volume(path):
    if path.is_dir():
        reader = sitk.ImageSeriesReader()
        ids = reader.GetGDCMSeriesIDs(str(path))
        check(ids and len(ids) == 1, "Provide one MR series per directory")
        files = reader.GetGDCMSeriesFileNames(str(path), ids[0])
        reader.SetFileNames(files)
        reader.MetaDataDictionaryArrayUpdateOn()
        im = reader.Execute()
        check(len(files) >= 3 and im.GetSize()[-1] == len(files),
              "Expected classic single-frame slices")
        def tag(i, key):
            return np.fromstring(reader.GetMetaData(i, key), sep="\\")
        for i in range(len(files)):
            check(reader.GetMetaData(i, "0008|0060").strip() == "MR"
                  and np.allclose(tag(i, "0020|0037"), tag(0, "0020|0037"), atol=1e-5)
                  and np.allclose(tag(i, "0028|0030"), tag(0, "0028|0030"))
                  and np.allclose(tag(i, "0020|0032"),
                                  im.TransformIndexToPhysicalPoint((0, 0, i)),
                                  atol=.05, rtol=0), "Inconsistent MR geometry")
    else:
        check(str(path).lower().endswith((".nii", ".nii.gz")), "Expected NIfTI")
        import nibabel as nib
        h = nib.load(path).header
        check(h.get_xyzt_units()[0] == "mm" and
              (h["qform_code"] or h["sform_code"]), "Need mm units and spatial affine")
        if h["qform_code"] and h["sform_code"]:
            check(np.allclose(h.get_qform(), h.get_sform(), atol=.001),
                  "Conflicting spatial transforms")
        im = sitk.ReadImage(str(path))
    check(im.GetDimension() == 3 and min(im.GetSize()) >= 3
          and im.GetNumberOfComponentsPerPixel() == 1, "Need scalar 3D volume")
    return im


def foreground(a):
    check(np.isfinite(a).all() and a.min() < a.max(), "Invalid or constant image")
    labels, n = ndi.label(a > threshold_otsu(a))
    check(n, "No foreground")
    return labels == np.bincount(labels.ravel())[1:].argmax() + 1


def build(path, mode="auto", label=None):
    if mode == "auto":
        mode = "xray" if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff") else "mri"
    check(label is None or (mode == "mask" and label > 0), "Use positive labels with mask mode")
    if mode == "xray":
        with Image.open(path) as img:
            check(getattr(img, "n_frames", 1) == 1, "One projection required")
            img = img.convert("F")
            img.thumbnail((512, 512))
            silhouette = foreground(np.asarray(img))[::-1]
        radius = ndi.distance_transform_edt(np.pad(silhouette, 1))[1:-1, 1:-1]
        # Arbitrary symmetric thickness from distance to the silhouette boundary.
        half = np.ceil(24 * radius / radius.max()).astype(int)
        mask = abs(np.arange(-24, 25)[:, None, None]) < half
        affine = np.eye(3)
        origin = -np.array(mask.shape[::-1]) / 2
        kind = "XRAY_INVENTED_DEPTH"
        units = "arbitrary"
    else:
        im = volume(path)
        a = sitk.GetArrayFromImage(im)
        if mode == "mask":
            check(np.isfinite(a).all() and np.all(a == np.floor(a)) and a.min() >= 0,
                  "Expected nonnegative integer segmentation")
            if label is None:
                check(a.max() <= 1, "Select one --label for a multiclass volume")
                label = 1
            mask = a == label
            kind = "LABEL_SURFACE"
        else:
            mask = foreground(a)
            kind = "MRI_BRIGHT_REGION_ONLY"
        ras = np.diag([-1., -1., 1.])
        affine = ras @ np.array(im.GetDirection()).reshape(3, 3) @ np.diag(im.GetSpacing())
        origin = ras @ im.GetOrigin()
        units = "mm RAS"
    return surface(mask, affine, origin, kind, units, label)


def surface(mask, affine, origin, kind, units, label, field=None):
    check(mask.sum() >= 8 and not mask.all(), "Empty, tiny or full selection")
    border = any(m[0].any() or m[-1].any() for m in
                 (mask.swapaxes(0, i) for i in range(3)))
    v, f, _, _ = marching_cubes(np.pad(mask if field is None else field, 1).astype('f'), .5, allow_degenerate=False)
    mesh = trimesh.Trimesh((v[:, ::-1] - 1) @ affine.T + origin, f, process=False)
    if mesh.volume < 0:
        mesh.invert()
    check(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0,
          "Mesh integrity failed")
    return mesh, dict(kind=kind, units=units, label=label, boundary_capped=bool(border),
                      triangles=len(f), bounds=mesh.bounds.tolist(),
                      warning="Research preview only. Verify against source. No clinical use.")


def save(mesh, report, output, blender, colors=None, fields=None):
    out = output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    mesh.export(str(out / (report["kind"] + ".obj")), include_normals=False)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    if colors is not None:
        (out / 'ambiguity.json').write_text(json.dumps(colors.tolist()))
        mask, ambiguity, origin = fields
        np.savez_compressed(out / 'grid.npz', mask=mask, ambiguity=ambiguity,
                            origin_ras_mm=origin, step_mm=2.)
    print(report)
    if blender:
        subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec",
                        "--python-exit-code", "1", "-P", str(Path(__file__).with_name("scene.py")),
                        "--", str(out)], check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--mode", choices=["auto", "mri", "mask", "xray"], default="auto")
    p.add_argument("--label", type=int)
    p.add_argument("--blender", help="Blender executable or full path")
    args = p.parse_args()
    mesh, report = build(args.input, args.mode, args.label)
    save(mesh, report, args.output, args.blender)
