"""
人脸训练脚本
输入组成员人脸图片，输出人脸编码权重文件 (.pkl)

使用方法：
    python train_face.py [图片1] [图片2] ...

示例：
    python train_face.py zjy6.jpg mzh.jpg
"""

import face_recognition
import pickle
import os
import sys

MODELS_DIR = "models"
OUTPUT_FILE = os.path.join(MODELS_DIR, "team_face_encodings.pkl")


def train_faces(image_paths):
    """
    训练组成员人脸编码
    
    Args:
        image_paths: 组员人脸图片路径列表
    
    Returns:
        data: 包含 encodings、names、count 的字典
    """
    if not image_paths:
        print("[错误] 未提供图片路径")
        sys.exit(1)
    
    encodings = []
    names = []
    
    for img_path in image_paths:
        if not os.path.exists(img_path):
            print(f"[警告] 图片不存在，跳过: {img_path}")
            continue
        
        # 从文件名提取人名（去掉扩展名）
        base_name = os.path.splitext(os.path.basename(img_path))[0]
        
        # 加载图片并检测人脸
        print(f"[训练] 处理: {img_path}")
        image = face_recognition.load_image_file(img_path)
        
        # 检测人脸编码
        face_encs = face_recognition.face_encodings(image)
        
        if len(face_encs) == 0:
            print(f"[警告] 未检测到人脸: {img_path}")
            continue
        
        if len(face_encs) > 1:
            print(f"[注意] 检测到 {len(face_encs)} 张人脸，使用第一张")
        
        encoding = face_encs[0]
        encodings.append(encoding)
        
        # 使用映射表获取中文名，回退到文件名
        name_map = {
            "zjy6": "zjy6",
            "mzh": "马紫晗",
        }
        name = name_map.get(base_name.lower(), base_name)
        names.append(name)
        
        print(f"  ✓ {name} - 人脸编码已提取 (128维)")
    
    if not encodings:
        print("[错误] 没有成功提取任何人脸编码")
        sys.exit(1)
    
    # 保存到文件
    os.makedirs(MODELS_DIR, exist_ok=True)
    
    data = {
        'encodings': encodings,
        'names': names,
        'count': len(names)
    }
    
    with open(OUTPUT_FILE, 'wb') as f:
        pickle.dump(data, f)
    
    print(f"\n[完成] 已训练 {len(names)} 位组员")
    for i, name in enumerate(names):
        print(f"  {i+1}. {name}")
    print(f"[保存] {OUTPUT_FILE}")
    
    return data


if __name__ == '__main__':
    # 默认搜索当前目录下的 jpg 图片
    if len(sys.argv) > 1:
        image_paths = sys.argv[1:]
    else:
        # 自动查找当前目录下的 jpg 图片
        image_paths = [f for f in os.listdir('.') 
                      if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
        if not image_paths:
            print("[错误] 当前目录下未找到图片文件")
            print("用法: python train_face.py zjy6.jpg mzh.jpg")
            sys.exit(1)
        print(f"[自动] 找到图片: {', '.join(image_paths)}")
    
    train_faces(image_paths)
