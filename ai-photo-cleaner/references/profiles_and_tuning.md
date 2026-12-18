# Parameter Reference & Camera Profiles

## 1. Mode Presets (`-m` / `--mode`)

| Parameter | `light` | `standard` | `strong` | Effect |
| :--- | :---: | :---: | :---: | :--- |
| Rotation Angle (deg) | ±0.20° – 0.45° | ±0.35° – 0.75° | ±0.60° – 1.10° | Breaks pixel grid & frequency watermarks |
| Resample Scale | 0.988 – 0.995 | 0.978 – 0.990 | 0.965 – 0.982 | Non-uniform bilinear -> Lanczos resampling |
| Radial Chromatic Aberration | 0.0005 | 0.0008 | 0.0012 | Simulates real lens corner dispersion |
| Luma Noise Std | 1.6 | 2.4 | 3.5 | Shadow-weighted CMOS luminance grain |
| Chroma Noise Std | 0.8 | 1.3 | 2.0 | Subtle color noise in shadows |
| Vignette Strength | 0.025 | 0.040 | 0.055 | Natural optical light falloff at corners |
| USM Sharpen Percent | 35 | 50 | 65 | Mimics smartphone ISP edge enhancement |
| JPEG Quality (4:2:0) | 90 – 94 | 86 – 91 | 82 – 88 | DCT quantization & chroma subsampling |

---

## 2. Built-in Camera Profiles (`--device`)

| ID | Device Name | Focal Length (35mm eq.) | Aperture | Typical Use Case |
| :---: | :--- | :---: | :---: | :--- |
| `0` | Apple iPhone 15 Pro | 24mm | f/1.78 | Daily life, street snaps, Xiaohongshu / Moments |
| `1` | Apple iPhone 16 Pro | 24mm | f/1.78 | Latest smartphone daily & lifestyle photos |
| `2` | Xiaomi 14 Ultra | 23mm | f/1.63 | High-contrast street / Leica-style mobile photography |
| `3` | Sony ILCE-7M4 (FE 35mm F1.4 GM) | 35mm | f/2.0 | Portraits, editorial, shallow depth-of-field shots |
| `4` | Xiaomi 13 | 21mm | f/2.0 | Daily life, selfies & wide-angle mobile shots |

---

## 3. Structured JSON Output Schema (`--json-output`)

```json
{
  "status": "ok | partial_error | error | fatal_error",
  "config": {
    "input": "./raw",
    "output": "./cleaned",
    "mode": "standard",
    "keep_size": false,
    "device": 0,
    "exif_template": null,
    "no_exif": false,
    "camera_name": true,
    "dry_run": false,
    "has_piexif": true
  },
  "summary": {
    "total": 3,
    "succeeded": 3,
    "failed": 0
  },
  "results": [
    {
      "src": "raw/01.png",
      "dst": "cleaned/IMG_20261218_214000_001.jpg",
      "status": "ok",
      "orig_size": [1024, 1536],
      "new_size": [1002, 1504],
      "rotation_deg": -0.512,
      "jpeg_quality": 89,
      "subsampling": "4:2:0",
      "exif_status": "injected_builtin",
      "device": "Apple iPhone 15 Pro",
      "timestamp": "2026:12:15 14:22:09"
    }
  ]
}
```
