# 视频特效处理系统

基于图像视觉技术的阿凡达风格视频特效处理 Web 应用。

## 项目结构

```
video_project/
├── app.py                     # Flask 后端服务
├── train_face.py              # 人脸训练脚本
├── requirements.txt           # Python 依赖
├── README.md                  # 本文件
├── templates/
│   └── index.html             # 前端页面
├── static/
│   ├── css/style.css          # 样式表
│   └── js/app.js              # 前端交互脚本
├── utils/
│   ├── __init__.py
│   └── video_processor.py     # 视频处理核心模块
├── models/
│   └── team_face_encodings.pkl # 训练后的人脸编码（需运行train_face.py生成）
├── llh.jpg                    # 组员1照片
└── mzh.jpg                    # 组员2照片
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 训练人脸模型

```bash
# 使用默认组员照片训练
python train_face.py

# 或指定成员照片和名字
python train_face.py --members llh.jpg mzh.jpg --names "李丽华" "王明志" --output models/team_face_encodings.pkl

# 验证训练结果
python train_face.py --verify models/team_face_encodings.pkl
```

### 3. 启动 Web 服务

```bash
python app.py
```

访问 `http://127.0.0.1:5000`

### 4. 使用网页

1. 拖拽视频文件到上传区域（或点击选择）
2. 勾选需要应用的特效：
   - 👽 **阿凡达风格化**：组员面部蓝色化
   - 🌳 **树木粉红色变换**：可调节透明度
   - ✨ **星星闪亮特效**：随机闪烁星星
3. 点击「开始处理视频」
4. 等待处理完成，预览结果
5. 点击「下载视频」保存到本地

## 核心功能

| 功能 | 说明 | 是否可选 |
|------|------|---------|
| 水印叠加 | 左上角显示课程名称和成员名字 | 自动 |
| 人脸识别打码 | 组员绿色框标记，路人强制模糊 | **强制** |
| 阿凡达风格化 | 组员面部蓝色风格化 | 可选 |
| 树木变色 | 绿色植物变为粉红色 | 可选 |
| 星星特效 | 随机闪烁星星 | 可选 |

### 特别说明

- **路人模糊为强制功能**，不受任何选项影响，始终生效
- 人脸识别使用 `face_recognition` 库（基于 dlib），需提前训练组成员
- 处理后的视频使用 MP4 格式输出

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传视频并开始处理 |
| GET | `/api/status/<task_id>` | 查询处理进度 |
| GET | `/api/preview/<task_id>` | 预览处理结果 |
| GET | `/api/download/<task_id>` | 下载处理后的视频 |

## 技术栈

- **后端**: Flask + OpenCV + face_recognition
- **前端**: 原生 HTML/CSS/JS（无框架依赖）
- **人脸识别**: dlib + face_recognition
- **图像处理**: OpenCV + NumPy

## 常见问题

### Q: 人脸编码文件不存在？
A: 需要先运行 `python train_face.py` 训练组成员人脸。

### Q: dlib 安装失败？
A: 确保已安装 CMake 和 C++ 编译工具：
```bash
# Ubuntu/Debian
sudo apt-get install cmake build-essential

# macOS
brew install cmake

# 然后重新安装
pip install dlib face-recognition
```
