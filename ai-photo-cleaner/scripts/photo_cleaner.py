#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI Photo Encoding Fingerprint Cleaner (Agent-Ready CLI)

Pipeline:
1. Pure RGB pixel-matrix reconstruction (strips PNG Info, XMP, IPTC, C2PA, old EXIF).
2. Micro geometric perturbation (random tiny rotation + zero-border inscribed crop + non-uniform resample).
3. Camera optics & CMOS sensor simulation (radial chromatic aberration, luma-aware noise, subtle vignette, mild ISP USM).
4. Lossy JPEG re-encoding with forced YCbCr 4:2:0 chroma subsampling.
5. Realistic camera/phone EXIF injection (built-in profiles via piexif, or real photo cloning via ExifTool).

Exit Codes:
  0 = All images processed successfully
  1 = Partial failure (some images failed)
  2 = Fatal error (invalid input path, missing required dependency, etc.)
"""

import argparse
import datetime
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter, ImageOps

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

try:
    import piexif
    HAS_PIEXIF = True
except ImportError:
    HAS_PIEXIF = False


PRESETS: Dict[str, dict] = {
    "light": {
        "angle_range": (0.2, 0.45),
        "scale_range": (0.988, 0.995),
        "ca_strength": 0.0005,
        "luma_noise": 1.6,
        "chroma_noise": 0.8,
        "vignette": 0.025,
        "sharpen_percent": 35,
        "jpeg_quality": (90, 94),
    },
    "standard": {
        "angle_range": (0.35, 0.75),
        "scale_range": (0.978, 0.990),
        "ca_strength": 0.0008,
        "luma_noise": 2.4,
        "chroma_noise": 1.3,
        "vignette": 0.04,
        "sharpen_percent": 50,
        "jpeg_quality": (86, 91),
    },
    "strong": {
        "angle_range": (0.6, 1.1),
        "scale_range": (0.965, 0.982),
        "ca_strength": 0.0012,
        "luma_noise": 3.5,
        "chroma_noise": 2.0,
        "vignette": 0.055,
        "sharpen_percent": 65,
        "jpeg_quality": (82, 88),
    },
}

CAMERA_PROFILES: List[dict] = [
    {
        "id": 0,
        "name": "Apple iPhone 15 Pro",
        "make": b"Apple",
        "model": b"iPhone 15 Pro",
        "software": b"17.6.1",
        "lens_make": b"Apple",
        "lens_model": b"iPhone 15 Pro back triple camera 6.765mm f/1.78",
        "focal_length": (6765, 1000),
        "focal_35mm": 24,
        "fnumber": (178, 100),
        "iso_choices": [64, 80, 100, 125, 160, 200, 320, 500],
        "shutter_choices": [(1, 60), (1, 100), (1, 120), (1, 250), (1, 500), (1, 1000)],
    },
    {
        "id": 1,
        "name": "Apple iPhone 16 Pro",
        "make": b"Apple",
        "model": b"iPhone 16 Pro",
        "software": b"18.1.1",
        "lens_make": b"Apple",
        "lens_model": b"iPhone 16 Pro back triple camera 6.765mm f/1.78",
        "focal_length": (6765, 1000),
        "focal_35mm": 24,
        "fnumber": (178, 100),
        "iso_choices": [50, 64, 100, 125, 200, 400],
        "shutter_choices": [(1, 60), (1, 120), (1, 240), (1, 480), (1, 1000)],
    },
    {
        "id": 2,
        "name": "Xiaomi 14 Ultra",
        "make": b"Xiaomi",
        "model": b"24031PN0DC",
        "software": b"HyperOS 2.0",
        "lens_make": b"Xiaomi",
        "lens_model": b"Leica Vario-Summilux 1:1.63-2.5/12-120 ASPH.",
        "focal_length": (872, 100),
        "focal_35mm": 23,
        "fnumber": (163, 100),
        "iso_choices": [50, 80, 100, 160, 250, 400],
        "shutter_choices": [(1, 50), (1, 100), (1, 200), (1, 400), (1, 800)],
    },
    {
        "id": 3,
        "name": "Sony ILCE-7M4",
        "make": b"SONY",
        "model": b"ILCE-7M4",
        "software": b"ILCE-7M4 v3.01",
        "lens_make": b"SONY",
        "lens_model": b"FE 35mm F1.4 GM",
        "focal_length": (350, 10),
        "focal_35mm": 35,
        "fnumber": (20, 10),
        "iso_choices": [100, 160, 200, 320, 400, 640],
        "shutter_choices": [(1, 125), (1, 250), (1, 500), (1, 1000), (1, 1600)],
    },
    {
        "id": 4,
        "name": "Xiaomi 13",
        "make": b"Xiaomi",
        "model": b"Xiaomi 13",
        "software": None,
        "lens_make": None,
        "lens_model": None,
        "focal_length": (2830, 1000),
        "focal_35mm": 21,
        "fnumber": (200, 100),
        "iso_choices": [50, 100, 160, 200, 400],
        "shutter_choices": [(1, 60), (1, 120), (1, 250), (1, 500)],
    },
]

SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}


def rebuild_pure_rgb(img_path: Path) -> Image.Image:
    """Load image into a clean RGB pixel matrix, dropping all container metadata."""
    with Image.open(img_path) as raw:
        raw = ImageOps.exif_transpose(raw)
        if raw.mode in ("RGBA", "LA") or (raw.mode == "P" and "transparency" in raw.info):
            bg = Image.new("RGB", raw.size, (255, 255, 255))
            rgba = raw.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            arr = np.array(bg, dtype=np.uint8, copy=True)
        else:
            arr = np.array(raw.convert("RGB"), dtype=np.uint8, copy=True)
    return Image.fromarray(arr, mode="RGB")


def geometric_perturb(
    img: Image.Image,
    angle_range: Tuple[float, float],
    scale_range: Tuple[float, float],
    keep_size: bool = True,
) -> Tuple[Image.Image, float]:
    """Micro rotation + zero-border inscribed crop + non-uniform resample."""
    orig_w, orig_h = img.size
    angle = random.uniform(*angle_range) * random.choice([-1, 1])
    rotated = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)

    rad = math.radians(abs(angle))
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    scale_inscribed = min(
        orig_w / (orig_w * cos_a + orig_h * sin_a),
        orig_h / (orig_w * sin_a + orig_h * cos_a),
    )
    crop_w = max(16, int(orig_w * scale_inscribed) - 2)
    crop_h = max(16, int(orig_h * scale_inscribed) - 2)

    left = (orig_w - crop_w) // 2
    top = (orig_h - crop_h) // 2
    cropped = rotated.crop((left, top, left + crop_w, top + crop_h))

    sx = random.uniform(*scale_range)
    sy = random.uniform(*scale_range)
    mid_w = max(16, int(cropped.width * sx))
    mid_h = max(16, int(cropped.height * sy))
    mid = cropped.resize((mid_w, mid_h), resample=Image.Resampling.BILINEAR)

    target_size = (orig_w, orig_h) if keep_size else (crop_w, crop_h)
    return mid.resize(target_size, resample=Image.Resampling.LANCZOS), round(angle, 3)


def apply_radial_chromatic_aberration(img: Image.Image, strength: float) -> Image.Image:
    """Simulate subtle radial optical chromatic aberration without edge borders."""
    if strength <= 0:
        return img

    w, h = img.size
    r, g, b = img.split()

    def scale_center_crop(channel: Image.Image, factor: float) -> Image.Image:
        nw = max(w + 2, int(round(w * factor)))
        nh = max(h + 2, int(round(h * factor)))
        resized = channel.resize((nw, nh), resample=Image.Resampling.BICUBIC)
        left = (nw - w) // 2
        top = (nh - h) // 2
        return resized.crop((left, top, left + w, top + h))

    r_shifted = scale_center_crop(r, 1.0 + strength)
    g_shifted = scale_center_crop(g, 1.0 + strength * 0.45)
    return Image.merge("RGB", (r_shifted, g_shifted, b))


def simulate_sensor_and_isp(
    img: Image.Image,
    ca_strength: float,
    luma_noise_std: float,
    chroma_noise_std: float,
    vignette_strength: float,
    sharpen_percent: int,
    rng: np.random.Generator,
) -> Image.Image:
    """Simulate lens CA, luma-correlated CMOS noise, mild vignette, and ISP sharpening."""
    img = apply_radial_chromatic_aberration(img, ca_strength)

    arr = np.asarray(img, dtype=np.float32)
    h, w, _ = arr.shape

    luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    shadow_weight = (0.65 + 0.85 * (1.0 - luma))[:, :, np.newaxis]

    luma_noise = rng.normal(0.0, luma_noise_std, size=(h, w, 1)).astype(np.float32)
    chroma_noise = rng.normal(0.0, chroma_noise_std, size=(h, w, 3)).astype(np.float32)
    arr = arr + (luma_noise + chroma_noise) * shadow_weight

    if vignette_strength > 0:
        yy, xx = np.ogrid[:h, :w]
        ny = (yy - h / 2.0) / (h / 2.0)
        nx = (xx - w / 2.0) / (w / 2.0)
        radius_sq = nx * nx + ny * ny
        mask = np.clip(1.0 - vignette_strength * radius_sq, 0.85, 1.0).astype(np.float32)
        arr *= mask[:, :, np.newaxis]

    arr = np.clip(arr, 0, 255).astype(np.uint8)
    out = Image.fromarray(arr, mode="RGB")

    if sharpen_percent > 0:
        out = out.filter(
            ImageFilter.UnsharpMask(radius=0.8, percent=sharpen_percent, threshold=3)
        )
    return out


def build_realistic_exif(width: int, height: int, profile: dict, dt: datetime.datetime) -> Optional[bytes]:
    """Generate realistic EXIF bytes via piexif."""
    if not HAS_PIEXIF:
        return None

    dt_bytes = dt.strftime("%Y:%m:%d %H:%M:%S").encode("ascii")
    iso = random.choice(profile["iso_choices"])
    shutter = random.choice(profile["shutter_choices"])

    zeroth_ifd = {
        piexif.ImageIFD.Make: profile["make"],
        piexif.ImageIFD.Model: profile["model"],
        piexif.ImageIFD.Orientation: 1,
        piexif.ImageIFD.XResolution: (72, 1),
        piexif.ImageIFD.YResolution: (72, 1),
        piexif.ImageIFD.ResolutionUnit: 2,
        piexif.ImageIFD.DateTime: dt_bytes,
        piexif.ImageIFD.YCbCrPositioning: 1,
    }
    if profile.get("software"):
        zeroth_ifd[piexif.ImageIFD.Software] = profile["software"]
    exif_ifd = {
        piexif.ExifIFD.ExposureTime: shutter,
        piexif.ExifIFD.FNumber: profile["fnumber"],
        piexif.ExifIFD.ExposureProgram: 2,
        piexif.ExifIFD.ISOSpeedRatings: iso,
        piexif.ExifIFD.DateTimeOriginal: dt_bytes,
        piexif.ExifIFD.DateTimeDigitized: dt_bytes,
        piexif.ExifIFD.FocalLength: profile["focal_length"],
        piexif.ExifIFD.ColorSpace: 1,
        piexif.ExifIFD.PixelXDimension: width,
        piexif.ExifIFD.PixelYDimension: height,
        piexif.ExifIFD.FocalLengthIn35mmFilm: profile["focal_35mm"],
        piexif.ExifIFD.SceneCaptureType: 0,
    }
    if profile.get("lens_make"):
        exif_ifd[piexif.ExifIFD.LensMake] = profile["lens_make"]
    if profile.get("lens_model"):
        exif_ifd[piexif.ExifIFD.LensModel] = profile["lens_model"]
    exif_dict = {"0th": zeroth_ifd, "Exif": exif_ifd, "GPS": {}, "1st": {}, "thumbnail": None}
    return piexif.dump(exif_dict)


def clone_exif_with_exiftool(
    target_jpg: Path,
    template_path: Path,
    width: int,
    height: int,
    dt: datetime.datetime,
) -> None:
    """Clone full EXIF/ICC metadata from a real photo while stripping old thumbnails."""
    exiftool_bin = shutil.which("exiftool")
    if not exiftool_bin:
        raise RuntimeError("exiftool not found in PATH. Install exiftool or omit --exif-template.")

    dt_str = dt.strftime("%Y:%m:%d %H:%M:%S")
    cmd = [
        exiftool_bin,
        "-overwrite_original",
        "-TagsFromFile", str(template_path),
        "-all:all",
        "-GPS:all=",
        "-ThumbnailImage=",
        "-PreviewImage=",
        "-Orientation=1",
        f"-ExifImageWidth={width}",
        f"-ExifImageHeight={height}",
        f"-DateTimeOriginal={dt_str}",
        f"-CreateDate={dt_str}",
        f"-ModifyDate={dt_str}",
        str(target_jpg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"exiftool failed: {res.stderr.strip()}")


def process_single_image(
    src_path: Path,
    dst_path: Path,
    mode: str,
    keep_size: bool,
    device_index: Optional[int],
    exif_template: Optional[Path],
    strip_all_exif: bool,
    rng: np.random.Generator,
) -> Dict[str, Any]:
    cfg = PRESETS[mode]
    img = rebuild_pure_rgb(src_path)
    orig_size = [img.width, img.height]

    img, applied_angle = geometric_perturb(
        img,
        angle_range=cfg["angle_range"],
        scale_range=cfg["scale_range"],
        keep_size=keep_size,
    )

    img = simulate_sensor_and_isp(
        img,
        ca_strength=cfg["ca_strength"],
        luma_noise_std=cfg["luma_noise"],
        chroma_noise_std=cfg["chroma_noise"],
        vignette_strength=cfg["vignette"],
        sharpen_percent=cfg["sharpen_percent"],
        rng=rng,
    )

    offset_seconds = random.randint(3600, 7 * 86400)
    fake_dt = datetime.datetime.now() - datetime.timedelta(seconds=offset_seconds)
    quality = random.randint(*cfg["jpeg_quality"])

    save_kwargs: Dict[str, Any] = {
        "format": "JPEG",
        "quality": quality,
        "subsampling": 2,  # YCbCr 4:2:0
        "optimize": True,
    }

    exif_status = "stripped"
    device_name = None

    if not strip_all_exif and exif_template is None:
        profile = (
            CAMERA_PROFILES[device_index % len(CAMERA_PROFILES)]
            if device_index is not None
            else random.choice(CAMERA_PROFILES)
        )
        device_name = profile["name"]
        exif_bytes = build_realistic_exif(img.width, img.height, profile, fake_dt)
        if exif_bytes:
            save_kwargs["exif"] = exif_bytes
            exif_status = "injected_builtin"
        else:
            exif_status = "skipped_missing_piexif"

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst_path, **save_kwargs)

    if not strip_all_exif and exif_template is not None:
        clone_exif_with_exiftool(dst_path, exif_template, img.width, img.height, fake_dt)
        exif_status = "cloned_template"
        device_name = f"template:{exif_template.name}"

    return {
        "src": str(src_path),
        "dst": str(dst_path),
        "status": "ok",
        "orig_size": orig_size,
        "new_size": [img.width, img.height],
        "rotation_deg": applied_angle,
        "jpeg_quality": quality,
        "subsampling": "4:2:0",
        "exif_status": exif_status,
        "device": device_name,
        "timestamp": fake_dt.strftime("%Y:%m:%d %H:%M:%S"),
    }


def emit_output(payload: Dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if payload["status"] == "fatal_error":
        print(f"[ERROR] {payload['error']}", file=sys.stderr)
        return

    s = payload["summary"]
    print(f"Mode: {payload['config']['mode']} | Total: {s['total']} | OK: {s['succeeded']} | Failed: {s['failed']}")
    for item in payload["results"]:
        if item["status"] == "ok":
            print(
                f"  [OK] {item['src']} -> {item['dst']} "
                f"({item['orig_size'][0]}x{item['orig_size'][1]} -> {item['new_size'][0]}x{item['new_size'][1]}, "
                f"Q={item['jpeg_quality']}, EXIF={item['exif_status']})"
            )
        elif item["status"] == "dry_run":
            print(f"  [DRY-RUN] {item['src']} -> {item['dst']}")
        else:
            print(f"  [FAIL] {item['src']}: {item['error']}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Clean AI-generated encoding fingerprints from photos (Agent-Ready CLI)."
    )
    parser.add_argument("-i", "--input", required=True, help="Input image file or directory path.")
    parser.add_argument("-o", "--output", default="./cleaned_photos", help="Output directory path.")
    parser.add_argument(
        "-m", "--mode",
        choices=["light", "standard", "strong"],
        default="standard",
        help="Cleaning intensity: light | standard | strong.",
    )
    parser.add_argument(
        "--device",
        type=int,
        default=None,
        choices=[0, 1, 2, 3, 4],
        help="Pin camera profile: 0=iPhone 15 Pro, 1=iPhone 16 Pro, 2=Xiaomi 14 Ultra, 3=Sony A7M4, 4=Xiaomi 13.",
    )
    parser.add_argument("--exif-template", default=None, help="Real photo path to clone EXIF via exiftool.")
    parser.add_argument("--no-exif", action="store_true", help="Export clean JPEG with zero EXIF.")
    parser.add_argument("--camera-name", action="store_true", help="Rename output as IMG_YYYYMMDD_HHMMSS_xxx.jpg.")
    parser.add_argument("--no-keep-size", action="store_true", help="Keep cropped non-standard dimensions (recommended).")
    parser.add_argument("--seed", type=int, default=None, help="Optional random seed for reproducibility.")
    parser.add_argument("--dry-run", action="store_true", help="Preview input/output mapping without writing files.")
    parser.add_argument("--json-output", action="store_true", help="Emit structured JSON report to stdout.")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
    rng = np.random.default_rng(args.seed)

    in_path = Path(args.input)
    out_dir = Path(args.output)
    template_path = Path(args.exif_template) if args.exif_template else None

    if not in_path.exists():
        emit_output({"status": "fatal_error", "error": f"Input path not found: {in_path}"}, args.json_output)
        return 2

    if template_path is not None and not template_path.exists():
        emit_output({"status": "fatal_error", "error": f"EXIF template not found: {template_path}"}, args.json_output)
        return 2

    if template_path is not None and not args.no_exif and not shutil.which("exiftool"):
        emit_output(
            {"status": "fatal_error", "error": "exiftool is required for --exif-template but was not found in PATH."},
            args.json_output,
        )
        return 2

    files = (
        [in_path]
        if in_path.is_file()
        else sorted([p for p in in_path.rglob("*") if p.suffix.lower() in SUPPORTED_EXTS])
    )
    if not files:
        emit_output({"status": "fatal_error", "error": f"No supported images found in: {in_path}"}, args.json_output)
        return 2

    results: List[Dict[str, Any]] = []
    succeeded = 0
    failed = 0
    batch_stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    for idx, f in enumerate(files, 1):
        if args.camera_name:
            dst = out_dir / f"IMG_{batch_stamp}_{idx:03d}.jpg"
        else:
            rel = f.relative_to(in_path) if in_path.is_dir() else Path(f.name)
            dst = (out_dir / rel).with_suffix(".jpg")

        if args.dry_run:
            results.append({"src": str(f), "dst": str(dst), "status": "dry_run"})
            succeeded += 1
            continue

        try:
            res = process_single_image(
                src_path=f,
                dst_path=dst,
                mode=args.mode,
                keep_size=not args.no_keep_size,
                device_index=args.device,
                exif_template=template_path,
                strip_all_exif=args.no_exif,
                rng=rng,
            )
            results.append(res)
            succeeded += 1
        except Exception as exc:
            results.append({"src": str(f), "dst": str(dst), "status": "error", "error": str(exc)})
            failed += 1

    payload = {
        "status": "ok" if failed == 0 else ("partial_error" if succeeded > 0 else "error"),
        "config": {
            "input": str(in_path),
            "output": str(out_dir),
            "mode": args.mode,
            "keep_size": not args.no_keep_size,
            "device": args.device,
            "exif_template": str(template_path) if template_path else None,
            "no_exif": args.no_exif,
            "camera_name": args.camera_name,
            "dry_run": args.dry_run,
            "has_piexif": HAS_PIEXIF,
        },
        "summary": {"total": len(files), "succeeded": succeeded, "failed": failed},
        "results": results,
    }
    emit_output(payload, args.json_output)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
