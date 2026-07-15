# AI 书法字体生成流水线 - 完整操作指南

## 概览

本流水线从碑帖拓片出发，通过 AI 风格迁移生成完整的中文书法字体（TTF格式）。

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Step 1     │    │  Step 2     │    │  Step 3     │    │  Step 4     │    │  Step 5     │
│  数据准备    │ -> │  模型训练    │ -> │  批量推理    │ -> │  矢量化      │ -> │  TTF打包    │
│             │    │             │    │             │    │             │    │             │
│ 碑帖->字图   │    │ GAN 训练     │    │ 6763字生成  │    │ 位图->SVG    │    │ SVG->TTF    │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
```

**硬件要求**：GTX 1060 6GB 或更高显存的 NVIDIA GPU

---

## 环境准备

### 1. 安装 Python 环境

```bash
# 推荐使用 conda 创建独立环境
conda create -n font_maker python=3.10
conda activate font_maker
```

### 2. 安装依赖

```bash
# 安装 PyTorch (CUDA 12.x)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 安装其他依赖
pip install -r requirements.txt

# 安装 Potrace (矢量化必需)
conda install -c conda-forge potrace
# 或者 Windows: 下载 potrace.exe 并加入 PATH
# https://potrace.sourceforge.net/#downloading
```

### 3. 验证安装

```bash
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA: {torch.cuda.is_available()}'); print(f'GPU: {torch.cuda.get_device_name(0)}')"
```

---

## Step 1: 数据准备

### 目标
- 从碑帖拓片中提取单个字符图片
- 创建 (源字体, 目标风格) 配对训练数据

### 1.1 准备碑帖拓片

将高清碑帖拓片放入 `pipeline_data/rubbings/` 目录：

```
pipeline_data/
└── rubbings/
    ├── ou_ti_1.jpg      # 欧体拓片1
    ├── ou_ti_2.jpg      # 欧体拓片2
    └── ou_ti_3.jpg      # 欧体拓片3
```

**拓片要求**：
- 分辨率：300dpi+
- 格式：JPG/PNG
- 质量：字迹清晰，无严重模糊或残缺
- 布局：最好是规整的网格布局（便于自动提取）

### 1.2 提取字符

```bash
# 从拓片中提取字符（网格布局）
python pipeline/data_prep.py extract pipeline_data/rubbings/ou_ti_1.jpg \
    -o pipeline_data/extracted \
    --rows 4 --cols 5
```

参数说明：
- `--rows/--cols`：拓片中的行列数（根据实际布局调整）
- `--rubbing`：输入是拓片（默认）
- `--manuscript`：输入是手稿（白底黑字）

### 1.3 渲染源字体

```bash
# 用宋体渲染标准字作为"骨架"
python pipeline/data_prep.py render-source \
    --source-font "C:/Windows/Fonts/simsun.ttc" \
    -o pipeline_data/dataset \
    --img-size 128 \
    --count 200
```

### 1.4 创建字符映射文件（**关键步骤**）

手工标注提取的字符，创建 `pipeline_data/char_map.json`：

```json
{
  "永": "char_0001.png",
  "国": "char_0002.png",
  "人": "char_0003.png",
  "大": "char_0004.png",
  ...
}
```

**建议**：
- 标注 150-300 个字符（覆盖常见偏旁部首）
- 优先标注结构丰富的字：永、国、龙、风、書、畫、鑫、森...
- 确保每种偏旁至少出现 3 次

### 1.5 构建训练数据对

```bash
python pipeline/data_prep.py build-pairs \
    --source-font "C:/Windows/Fonts/simsun.ttc" \
    --target-dir pipeline_data/extracted \
    --char-map pipeline_data/char_map.json \
    -o pipeline_data/dataset \
    --img-size 128 \
    --count 200
```

输出结构：
```
pipeline_data/dataset/
├── pairs/          # 并排图片（源|目标）
│   ├── U6C38.png   # "永" 的配对图
│   └── ...
├── source/         # 源字体单独
├── target/         # 目标风格单独
└── dataset.json    # 元数据
```

---

## Step 2: 模型训练

### 目标
- 训练 GAN 模型学习欧体书法风格
- 让 AI 学会将标准字转换为欧体风格

### 2.1 开始训练

```bash
python pipeline/train.py \
    --data-dir pipeline_data/dataset \
    --output pipeline_data/checkpoints \
    --epochs 100 \
    --batch-size 4 \
    --lr 0.0002 \
    --img-size 128 \
    --base-channels 32
```

**参数说明**（针对 6GB 显存优化）：
| 参数 | 推荐值 | 说明 |
|---|---|---|
| `--batch-size` | 4 | 6GB显存用4，8GB可用8 |
| `--epochs` | 100-200 | 100 epoch 约 4-8 小时 |
| `--lr` | 0.0002 | Adam 学习率 |
| `--lambda-l1` | 100 | L1 重建损失权重 |
| `--base-channels` | 32 | 基础通道数（6GB用32，8GB用64）|

### 2.2 监控训练

训练过程中查看：
- **Console 输出**：实时 loss 值
- **samples/ 目录**：每 5 epoch 生成对比图
  - 左：源字（宋体）
  - 中：目标（欧体原字）
  - 右：AI生成

### 2.3 判断训练是否完成

好的训练结果特征：
- L1 loss 稳定下降并趋于平稳
- samples 中生成的字与目标字风格接近
- 笔画粗细一致，无明显伪影

### 2.4 断点续训

```bash
# 从上次中断处继续训练
python pipeline/train.py \
    --data-dir pipeline_data/dataset \
    --output pipeline_data/checkpoints \
    --epochs 200 \
    --resume pipeline_data/checkpoints/latest.pth
```

---

## Step 3: 批量推理

### 目标
- 用训练好的模型生成完整的 6763 个 GB2312 字符

### 3.1 生成全部字符

```bash
python pipeline/inference.py \
    --checkpoint pipeline_data/checkpoints/best.pth \
    --source-font "C:/Windows/Fonts/simsun.ttc" \
    --output pipeline_data/generated \
    --batch-size 16 \
    --full
```

**参数说明**：
- `--checkpoint`：使用训练过程中 L1 最低的模型（best.pth）
- `--batch-size`：推理可用更大 batch（16-32）
- `--full`：生成完整 GB2312（6763字），不加则生成前 100 字

### 3.2 检查生成结果

```
pipeline_data/generated/
├── U4E00.png       # "一"
├── U4E01.png       # "丁"
├── U6C38.png       # "永"
├── ...
└── manifest.json   # 生成记录（成功/失败统计）
```

**质量检查**：
1. 随机抽查 20-30 个字
2. 检查笔画粗细是否一致
3. 检查同一偏旁在不同字中是否保持风格一致

---

## Step 4: 矢量化

### 目标
- 将位图（PNG）转换为矢量路径（SVG）
- 这是字体质量的关键步骤！

### 4.1 安装 Potrace

**Windows**：
1. 下载 https://potrace.sourceforge.net/#downloading
2. 解压，将 `potrace.exe` 所在目录加入系统 PATH

**Mac/Linux**：
```bash
brew install potrace   # Mac
apt install potrace    # Ubuntu
```

### 4.2 运行矢量化

```bash
python pipeline/vectorize.py \
    --input pipeline_data/generated \
    --output pipeline_data/svg \
    --manifest pipeline_data/generated/manifest.json \
    --turdsize 3 \
    --alphamax 1.0
```

**关键参数**：
| 参数 | 推荐值 | 说明 |
|---|---|---|
| `--turdsize` | 2-5 | 去除小于该尺寸的噪点（像素）|
| `--alphamax` | 0.8-1.2 | 曲线平滑度，越小越平滑 |
| `--svg-size` | 1000 | SVG 画布大小 |

**调参建议**：
- 笔画太细断裂 → 降低 `--turdsize`
- 笔画太粗粘连 → 增加 `--turdsize`
- 棱角太多 → 降低 `--alphamax`
- 丢失细节 → 增加 `--alphamax`

### 4.3 检查矢量化结果

用浏览器打开几个 SVG 文件，放大 400% 检查：
- 曲线是否平滑
- 笔画端点是否圆润
- 相邻笔画是否正确合并

---

## Step 5: TTF 打包

### 目标
- 将所有 SVG 字形打包成标准 .ttf 字体文件

### 5.1 构建字体

```bash
python pipeline/ttf_builder.py \
    --svg-dir pipeline_data/svg \
    --output pipeline_data/ou_ti_ai.ttf \
    --manifest pipeline_data/svg/vector_manifest.json \
    --font-name "OuTiAI" \
    --family-name "Ou Ti AI" \
    --upem 1000
```

### 5.2 安装字体

**Windows**：
- 右键 `ou_ti_ai.ttf` → 安装
- 或复制到 `C:\Windows\Fonts\`

**Mac**：
- 双击字体文件 → 安装

### 5.3 测试字体

1. 打开 Word / Photoshop
2. 选择 "Ou Ti AI" 字体
3. 输入一段文字查看效果

---

## 质量优化清单

### 数据质量（最重要）
- [ ] 拓片清晰度 300dpi+
- [ ] 标注 200+ 个字符
- [ ] 覆盖所有常见偏旁部首
- [ ] 手动剔除模糊/残缺的字

### 训练质量
- [ ] L1 loss 稳定下降
- [ ] samples 中生成质量良好
- [ ] 训练 100+ epochs

### 矢量化质量
- [ ] 调整 Potrace 参数到最佳
- [ ] 放大检查曲线平滑度
- [ ] 检查笔画端点圆润度

### 字体质量
- [ ] 字宽一致性
- [ ] 字间距合理性
- [ ] 安装后实际排版测试

---

## 常见问题

### Q: 训练很慢怎么办？
- 减少 `--epochs` 到 50 先快速验证
- 增加 `--base-channels` 到 64（需要 8GB+ 显存）
- 用 cloud GPU（AutoDL 约 ¥1-2/小时）

### Q: 生成的字质量不好？
1. 检查训练数据质量（最重要）
2. 增加训练 epoch 数
3. 调整 `--lambda-l1` 参数

### Q: 矢量化后笔画断裂？
- 降低 `--turdsize` 到 1-2
- 增加输入图片分辨率（`--img-size 256`）

### Q: 字体安装后某些字显示不了？
- 检查该字是否在 GB2312 范围内
- 检查 manifest.json 是否有该字的生成记录

---

## 快捷操作

### 一键运行全流程（使用 batch 脚本）

```
双击运行：
00_install_deps.bat   # 安装依赖
01_prepare_data.bat   # 数据准备
02_train.bat          # 训练模型
03_inference.bat      # 批量生成
04_vectorize.bat      # 矢量化
05_build_ttf.bat      # 打包TTF
```

### 快速测试（少量字符）

```bash
# 只用 20 个字快速验证流水线
python pipeline/data_prep.py render-source --source-font simsun.ttc -o test_data --count 20
python pipeline/train.py --data-dir test_data --output test_ckpt --epochs 10 --batch-size 4
python pipeline/inference.py --checkpoint test_ckpt/best.pth --source-font simsun.ttc -o test_gen --count 20
python pipeline/vectorize.py --input test_gen --output test_svg
python pipeline/ttf_builder.py --svg-dir test_svg --output test.ttf
```

---

## 文件结构

```
shufa/
├── pipeline/                    # AI字体生成流水线
│   ├── data_prep.py            # 数据准备
│   ├── model.py                # GAN 模型定义
│   ├── train.py                # 训练脚本
│   ├── inference.py            # 批量推理
│   ├── vectorize.py            # 矢量化
│   ├── ttf_builder.py          # TTF 打包
│   ├── 00_install_deps.bat     # 安装依赖
│   ├── 01_prepare_data.bat     # 步骤1
│   ├── 02_train.bat            # 步骤2
│   ├── 03_inference.bat        # 步骤3
│   ├── 04_vectorize.bat        # 步骤4
│   └── 05_build_ttf.bat        # 步骤5
│
├── pipeline_data/              # 数据目录（运行时创建）
│   ├── rubbings/               # 输入的碑帖拓片
│   ├── extracted/              # 提取的字符图片
│   ├── dataset/                # 训练数据对
│   ├── checkpoints/            # 模型检查点
│   ├── generated/              # 生成的字符图片
│   ├── svg/                    # 矢量化后的SVG
│   └── ou_ti_ai.ttf            # 最终字体文件
│
├── shufa/                      # 字帖生成系统（已有）
├── main.py                     # 字帖CLI
├── webapp.py                   # 字帖Web界面
└── requirements.txt            # 依赖
```

---

## 时间预估

| 步骤 | 时间 |
|---|---|
| 环境搭建 | 30 分钟 |
| 数据准备（含手工标注） | 2-3 天 |
| 模型训练 | 4-8 小时 |
| 批量推理 | 30-60 分钟 |
| 矢量化 | 10-20 分钟 |
| TTF 打包 | 5 分钟 |
| 质量检查与调优 | 1-2 天 |
| **总计** | **约 1 周** |
