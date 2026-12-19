# skillLists

这个仓库用来存放日常整理与维护的 Agent Skills，支持按需克隆并安装到本地配置目录中直接调用。

## 已收录 Skills

| Skill 名称 | 分类 | 简介 | 入口文件 |
| :--- | :--- | :--- | :--- |
| **faceless-photo-prompting** | 生图提示词 | 不露脸氛围感拍法提示词 Skill（内置 9 张画册共 36 式不露脸拍法 `01–36`，含对镜手机挡脸多姿态连拍组 `33–36`，支持简易模式、挑选模式、单编号反推 + A–H 同系延伸、自由组合与参考图替换） | [SKILL.md](./faceless-photo-prompting/SKILL.md) / [使用说明](./faceless-photo-prompting/README.md) |
| **ai-photo-cleaner** | 图像后处理 | AI 照片编码指纹清理 Skill（通过纯 RGB 像素重建、微几何扰动、光学/CMOS 传感器模拟、YCbCr 4:2:0 重编码与真实相机 EXIF 注入，去除编码层 AI 生成痕迹并支持批量处理） | [SKILL.md](./ai-photo-cleaner/SKILL.md) / [使用说明](./ai-photo-cleaner/README.md) |

## 目录结构

```text
skillLists/
├── README.md
├── faceless-photo-prompting/   # 不露脸氛围感拍法提示词 Skill
└── ai-photo-cleaner/           # AI 照片编码指纹清理 Skill
```

## 快速安装（Antigravity）

将对应 Skill 文件夹复制到全局 Skills 目录即可在任意对话中自动发现：

- **Windows**：`%USERPROFILE%\.gemini\config\skills\<skill-name>\`
- **macOS / Linux**：`~/.gemini/config/skills/<skill-name>/`

### 安装示例（以 `ai-photo-cleaner` 为例）

```bash
git clone --depth 1 https://github.com/bobo12342/skillLists.git
# 将 ai-photo-cleaner 复制到全局 skills 目录后，如包含 requirements.txt 则安装依赖：
pip install -r ~/.gemini/config/skills/ai-photo-cleaner/requirements.txt
```

> 提示：仅包含提示词与素材的 Skill（如 `faceless-photo-prompting`）复制目录即可使用，无需额外安装依赖。
