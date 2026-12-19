# ai-photo-cleaner（AI 照片编码指纹清理 Skill）

通过本地 Python 脚本对 AI 生成照片进行编码层“去 AI 痕迹”处理，支持单张或批量转换，使输出照片在元数据、像素网格、噪点统计与 JPEG 编码特征上更贴近真实手机或相机直出照片。

## 核心能力

- **容器与元数据清理**：通过纯 RGB 像素重建，彻底剥离 PNG `tEXt`/`iTXt` 提示词与工作流信息、XMP、IPTC、C2PA 声明、GPS 定位信息与旧 EXIF。
- **空域 / 频域水印扰动**：结合微角度旋转、无黑边内接裁剪与非均匀重采样，破坏像素网格对齐及常见 LSB/DCT/DWT 水印。
- **光学与传感器模拟**：注入径向色差、亮度相关的 CMOS 传感器噪点、轻微暗角、温和 ISP 锐化，并强制以 YCbCr `4:2:0` 进行 JPEG 重编码，打破 VAE 过度平滑特征。
- **真实设备 EXIF 注入**：支持使用 `piexif` 注入内置手机/相机型号档案，或通过可选工具 `exiftool` 克隆真实样张的完整 EXIF 与 ICC 色彩配置（自动剥离陈旧缩略图）。

> **适用边界**：本 Skill 处理的是**编码层与元数据层指纹**，不修复画面语义瑕疵（如手部畸形、塑料肤质、不合理光影）；如原图含强潜空间水印（如 SynthID），建议先经本地低重绘幅度（`0.15–0.25`）无水印图生图过一遍再执行本脚本。

## 目录结构

```text
ai-photo-cleaner/
├── SKILL.md                        # Skill 核心指令规范
├── README.md                       # 使用说明
├── requirements.txt                # Python 依赖（pillow / numpy / piexif）
├── tool_schema.json                # 工具参数 Schema 定义
├── scripts/
│   └── photo_cleaner.py            # 核心处理脚本
└── references/
    └── profiles_and_tuning.md      # 档位参数与内置机型档案明细
```

## 环境准备

```bash
pip install -r requirements.txt
python -c "import PIL, numpy, piexif; print('OK')"
```

- `exiftool` 为**可选项**，仅在使用 `--exif-template <真实照片.jpg>` 克隆参考图 EXIF/ICC 时需要安装。

## 常用参数与内置机型

### 清理强度档位（`-m` / `--mode`）

| 档位 | 适用场景 | 特点 |
| :--- | :--- | :--- |
| `light` | 人像 / 面部特写 | 克制噪点与锐化，避免破坏皮肤观感 |
| `standard`（默认） | 日常照片 / 社交媒体发布 | 画质自然度与去指纹效果均衡 |
| `strong` | 严格审核平台 / 强抗检测优先 | 更强的几何扰动、CMOS 颗粒与 JPEG 量化 |

### 内置相机档案（`--device`）

| ID | 设备型号 | 等效焦距 / 光圈 | 典型场景 |
| :---: | :--- | :---: | :--- |
| `0` | Apple iPhone 15 Pro | 24mm / f/1.78 | 日常生活、街拍、小红书/朋友圈 |
| `1` | Apple iPhone 16 Pro | 24mm / f/1.78 | 新款手机日常随拍 |
| `2` | Xiaomi 14 Ultra | 23mm / f/1.63 | 高反差街拍、徕卡风格移动摄影 |
| `3` | Sony ILCE-7M4 (FE 35mm F1.4 GM) | 35mm / f/2.0 | 人像、杂志感、浅景深照片 |
| `4` | Xiaomi 13 | 21mm / f/2.0 | 日常生活、自拍与广角随拍 |

> 同组多图/同次拍摄建议固定 `--device`（如 `--device 0`）并搭配 `--camera-name`，避免同一组照片出现多个不同相机品牌。

## 使用示例

### 在对话中直接触发

- “用 `ai-photo-cleaner` 帮我把 `D:\photos\raw` 里的 AI 照片做一下去 AI 编码痕迹处理，按 iPhone 15 Pro 导出”
- “帮我把这张人像用 `light` 模式清理一下元数据并去掉 1024×1024 尺寸特征”

### 命令行调用

```bash
python scripts/photo_cleaner.py \
  -i "<输入文件或目录>" \
  -o "<输出目录>" \
  -m standard \
  --no-keep-size \
  --device 0 \
  --camera-name \
  --json-output
```

完整参数表与 JSON 输出结构详见 [references/profiles_and_tuning.md](./references/profiles_and_tuning.md)。
