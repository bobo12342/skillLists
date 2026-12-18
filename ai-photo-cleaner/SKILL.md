---
name: ai-photo-cleaner
description: Remove encoding-level AI generation fingerprints from photos via pure RGB pixel reconstruction, micro geometric perturbation, optical/CMOS sensor simulation, YCbCr 4:2:0 JPEG re-encoding, and realistic camera EXIF injection. Trigger when the user asks to clean AI image encoding traces, strip AI metadata/PNG Info/C2PA/watermarks, make AI-generated photos match real smartphone or camera encoding signatures, or batch-process AI photos before publishing.
---

# AI Photo Encoding Cleaner (`ai-photo-cleaner`)

## 1. Scope & Capabilities

This skill strips machine-detectable encoding fingerprints from AI-generated photos by running `scripts/photo_cleaner.py`.

**What this skill solves:**
- **Container & Metadata**: Strips PNG `tEXt`/`iTXt` prompts/workflows, XMP, IPTC, C2PA claims, and old EXIF via pure RGB pixel reconstruction.
- **Spatial / Frequency Watermarks**: Disrupts pixel-grid alignment and LSB/DCT/DWT watermarks via micro rotation, zero-border inscribed cropping, and non-uniform resampling.
- **Statistical & Spectral Fingerprints**: Breaks VAE oversmoothing by injecting radial chromatic aberration, luma-correlated CMOS sensor noise, subtle vignetting, mild ISP sharpening, and forced YCbCr `4:2:0` JPEG re-encoding.
- **Device Provenance**: Injects realistic smartphone/camera EXIF profiles (via `piexif`) or clones a real reference photo's full EXIF/ICC profile (via `exiftool`, while stripping stale embedded thumbnails).

**What this skill does NOT solve (inform user if applicable):**
- **Semantic / Visual AI artifacts** (deformed hands, plastic skin, impossible lighting).
- **Strong latent-space watermarks** (e.g., SynthID) — if the source is known to contain latent watermarks, advise running a low-denoise (0.15–0.25) local watermark-free Img2Img pass *before* this script.

---

## 2. Environment Pre-Check

Before first execution in a new environment, verify dependencies:

```bash
python -c "import PIL, numpy, piexif; print('OK')"
```

If any package is missing, install via:

```bash
pip install -r requirements.txt
```

> Note: `exiftool` is **optional** and only required when passing `--exif-template <real_photo.jpg>`.

---

## 3. Parameter Decision Rules (MANDATORY)

Choose CLI flags deterministically based on the user's task rather than asking unnecessary questions:

| Scenario | Recommended Flags | Reason |
| :--- | :--- | :--- |
| **Portrait / Close-up face** | `-m light --no-keep-size` | Prevents excessive noise on skin while removing AI standard dimensions (e.g., 1024x1024). |
| **General photo / Social media (Default)** | `-m standard --no-keep-size` | Best balance between natural photo look and fingerprint disruption. |
| **Strict platform / Anti-detection priority** | `-m strong --no-keep-size` | Stronger perturbation, CMOS grain, and JPEG quantization. |
| **Multi-photo album / Same shoot set** | Add `--device 0` (or fixed `0/1/2/3`) + `--camera-name` | **CRITICAL**: Never let photos in the same set randomize across different camera brands. |
| **User provides a real phone photo as EXIF reference** | Add `--exif-template "<path>"` | Clones authentic device tags & ICC profile via `exiftool`. |
| **User explicitly wants zero metadata** | Add `--no-exif` | Exports pure 4:2:0 JPEG without any EXIF block. |

For detailed parameter values and device profile IDs (`0`–`3`), read `references/profiles_and_tuning.md`.

---

## 4. Execution Workflow

1. **Locate input & decide output path**:
   - Never overwrite source files in place. Default output to `<input_parent>/cleaned_photos` (or user-specified folder).
2. **Optional preview for large batches (>20 files) or sensitive directories**:
   - Run with `--dry-run --json-output` first to confirm file count and destination paths.
3. **Execute with `--json-output`** (ALWAYS pass `--json-output` so stdout is machine-parseable):

```bash
python scripts/photo_cleaner.py \
  -i "<INPUT_FILE_OR_DIR>" \
  -o "<OUTPUT_DIR>" \
  -m standard \
  --no-keep-size \
  --device 0 \
  --camera-name \
  --json-output
```

4. **Parse JSON Result & Verify Exit Code**:
   - Exit code `0`: All succeeded.
   - Exit code `1`: Partial failure — inspect items with `"status": "error"` in `results`.
   - Exit code `2`: Fatal error — read top-level `"error"` field and fix before retrying.
   - Check `exif_status`: if it returns `"skipped_missing_piexif"`, inform the user or install `piexif` and re-run.
5. **Report Concisely to User**:
   - State total processed count, output directory, mode used, camera profile applied, and any failed files.

---

## 5. Error Handling

- **`Input path not found`**: Verify path quoting (especially with spaces or Chinese characters).
- **`exiftool is required for --exif-template`**: Either install `exiftool` or fall back to built-in profiles by dropping `--exif-template` and passing `--device 0`.
- **`skipped_missing_piexif`**: Run `pip install piexif` and re-run if EXIF injection is desired.
