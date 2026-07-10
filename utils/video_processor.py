"""
视频处理工具模块
负责视频读取、特效应用、人脸检测与识别、帧合成等核心功能
"""

import cv2
import numpy as np
import pickle
import os
import random
import face_recognition
from PIL import Image, ImageDraw, ImageFont


class VideoEffectsProcessor:
    """视频特效处理器 - 逐帧处理视频"""
    
    def __init__(self, input_path, output_path, encodings_path='models/team_face_encodings.pkl',
                 enable_avatar=False, enable_tree=False, enable_stars=False, tree_alpha=0.7):
        """
        初始化视频处理器
        
        Args:
            input_path: 输入视频路径
            output_path: 输出视频路径
            encodings_path: 组成员人脸编码文件路径
            enable_avatar: 是否启用阿凡达风格化
            enable_tree: 是否启用树木变色
            enable_stars: 是否启用星星特效
            tree_alpha: 树木变色透明度 (0.0~1.0)
        """
        self.input_path = input_path
        self.output_path = output_path
        self.enable_avatar = enable_avatar
        self.enable_tree = enable_tree
        self.enable_stars = enable_stars
        self.tree_alpha = tree_alpha
        
        # 加载组成员人脸编码
        self.team_encodings = self._load_team_encodings(encodings_path)
        
        # 组成员首次出现标记: {member_name: first_frame_index}
        # 记录首次出现的帧号，用于控制标签显示1秒后消失
        self.identified_members = {}
        
        # 打开视频
        self.cap = cv2.VideoCapture(input_path)
        if not self.cap.isOpened():
            raise ValueError(f"无法打开视频: {input_path}")
        
        # 视频属性
        self.fps = int(self.cap.get(cv2.CAP_PROP_FPS))
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 输出视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.out = cv2.VideoWriter(output_path, fourcc, self.fps, (self.width, self.height))
        
        # 帧索引
        self.frame_index = 0

        # # 当前存在的星星
        self.active_stars = []

        # 最大同时存在的星星数量
        self.max_stars = 20
        
        # 水印信息
        self.course_name = "图像视觉技术课程"
        self.team_members_text = "小组成员: zjy6, 马紫晗"
        
        print(f"[处理器] 初始化完成")
        print(f"  - 视频: {self.width}x{self.height}, {self.fps}fps")
        print(f"  - 组员: {len(self.team_encodings['names'])} 人")
        print(f"  - 特效: 阿凡达={'开' if enable_avatar else '关'}, "
              f"树木={'开' if enable_tree else '关'}, "
              f"星星={'开' if enable_stars else '关'}")
    
    def _load_team_encodings(self, path):
        """加载组成员人脸编码"""
        if not os.path.exists(path):
            print(f"[警告] 人脸编码文件不存在: {path}，创建空编码")
            return {'encodings': [], 'names': [], 'count': 0}
        
        with open(path, 'rb') as f:
            data = pickle.load(f)
        
        print(f"[加载] 组成员人脸编码: {data['count']} 人")
        for i, name in enumerate(data['names']):
            print(f"  {i+1}. {name}")
        
        return data
    
    def _put_chinese_text(self, img, text, pos, font_size=20, color=(0, 0, 0)):
        """
        在OpenCV图像上绘制中文文本（使用PIL）
        
        Args:
            img: OpenCV BGR图像
            text: 要绘制的文本
            pos: (x, y) 位置
            font_size: 字体大小
            color: 文字颜色 (B, G, R)
        """
        # OpenCV BGR → PIL RGB
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(img_rgb)
        draw = ImageDraw.Draw(pil_img)
        
        # 尝试加载中文字体
        font = None
        font_paths = [
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "/usr/share/fonts/truetype/arphic/uming.ttc",
            "/usr/share/fonts/truetype/arphic/ukai.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/msyh.ttc",
        ]
        for fp in font_paths:
            if os.path.exists(fp):
                try:
                    font = ImageFont.truetype(fp, font_size)
                except Exception:
                    continue
                break
        
        if font is None:
            # 回退到默认字体（不支持中文，但至少不会崩溃）
            font = ImageFont.load_default()
        
        draw.text(pos, text, font=font, fill=color[::-1])  # BGR→RGB
        
        # PIL RGB → OpenCV BGR
        img_rgb = np.array(pil_img)
        img[:] = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
    
    # ==================== 功能1: 水印 ====================
    
    def add_watermark(self, frame):
        """
        在帧左上角添加课程名称和成员水印
        
        设计思路：
        - 使用半透明背景提高文字可读性
        - 采用双层文字结构（课程名+成员名），层级清晰
        - 水印位置固定在左上角，使用padding保证美观
        """
        h, w = frame.shape[:2]
        overlay = frame.copy()
        
        # 计算文字尺寸
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale_course = 0.7
        font_scale_members = 0.5
        thickness = 2
        
        (tw1, th1), baseline1 = cv2.getTextSize(self.course_name, font, font_scale_course, thickness)
        (tw2, th2), baseline2 = cv2.getTextSize(self.team_members_text, font, font_scale_members, 1)
        
        # 水印背景
        padding = 12
        gap = 8
        bg_width = max(tw1, tw2) + padding * 2
        bg_height = th1 + th2 + padding * 2 + gap
        
        # 绘制半透明背景
        cv2.rectangle(overlay, (10, 10), (10 + bg_width, 10 + bg_height), (30, 30, 30), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        
        # 绘制文字
        self._put_chinese_text(
            frame,
            self.course_name,
            (20, 20),
            font_size=24,
            color=(255,255,255)
        )

        self._put_chinese_text(
            frame,
            self.team_members_text,
            (20, 50),
            font_size=18,
            color=(200,200,200)
        )
        
        return frame
    
    # ==================== 功能2: 人脸检测与识别 ====================
    
    def detect_and_recognize_faces(self, frame):
        """
        检测帧中的所有人脸，并判断是否为组成员
        
        返回格式:
        [
            {
                'location': (top, right, bottom, left),  # face_recognition 格式
                'box': (x, y, w, h),                      # OpenCV 格式
                'encoding': np.ndarray,                    # 128维人脸编码
                'is_team_member': bool,                    # 是否组成员
                'member_name': str or None,                # 成员名字
                'first_appearance': bool                   # 是否首次出现
            }
        ]
        
        设计思路：
        - 使用 face_recognition 库的 face_locations 和 face_encodings
        - HOG模型速度较快，适合视频处理
        - 通过欧氏距离阈值判断人脸匹配（tolerance=0.45）
        """
        # 缩小图片加速处理（保持宽高比）
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        
        # 检测人脸位置
        face_locations = face_recognition.face_locations(rgb_small, model='hog')
        
        if not face_locations:
            return []
        
        # 提取人脸编码
        face_encodings = face_recognition.face_encodings(rgb_small, face_locations)
        
        results = []
        for i, (loc, encoding) in enumerate(zip(face_locations, face_encodings)):
            # 缩放回原始尺寸
            top, right, bottom, left = loc
            top *= 2; right *= 2; bottom *= 2; left *= 2
            
            x, y = left, top
            w, h = right - left, bottom - top
            
            # 判断是否组成员
            is_team_member = False
            member_name = None
            first_appearance = False
            
            if self.team_encodings['encodings']:
                # 计算与所有已注册组员的距离
                distances = face_recognition.face_distance(
                    self.team_encodings['encodings'], encoding
                )
                
                # 找到最小距离
                min_idx = np.argmin(distances)
                min_distance = distances[min_idx]
                
                # 阈值0.45以下认为是同一人
                if min_distance < 0.45:
                    is_team_member = True
                    member_name = self.team_encodings['names'][min_idx]
                    
                    # 检查是否首次出现（记录帧号）
                    if member_name not in self.identified_members:
                        first_appearance = True
                        self.identified_members[member_name] = self.frame_index
                        print(f"[识别] 组成员首次出现: {member_name} (帧{self.frame_index})")
            
            results.append({
                'location': (top, right, bottom, left),
                'box': (x, y, w, h),
                'encoding': encoding,
                'is_team_member': is_team_member,
                'member_name': member_name,
                'first_appearance': first_appearance
            })
        
        return results
    
    def apply_face_processing(self, frame, face_results):
        """
        应用人脸处理：
        - 组成员：绿色矩形框 + 姓名标签（首次出现）
        - 非组成员（路人）：强制高斯模糊打码
        
        设计思路：
        - 非组员模糊为强制功能，不受任何选项控制
        - 首次出现的组员需要额外标注姓名
        - 使用高斯模糊保证视觉效果自然
        """
        for face in face_results:
            x, y, w, h = face['box']
            
            if face['is_team_member']:
                # 组员 - 绿色矩形框
                color = (0, 255, 0)  # 绿色
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                
                # 判断是否需要显示"首次"标签
                # 条件：首次出现后持续显示 15 帧再消失
                member_name = face['member_name']
                show_label = False
                if member_name and member_name in self.identified_members:
                    first_frame = self.identified_members[member_name]
                    if self.frame_index - first_frame < 15:
                        show_label = True
                
                if show_label:
                    # 显示姓名标签（首次出现后1秒内）
                    name = member_name or "组员"
                    label = f"{name} (首次)"
                    
                    # 标签背景
                    font_size = 18
                    label_y = y - 12 if y > 40 else y + h + 28
                    
                    estimated_width = len(label) * font_size + 12
                    estimated_height = font_size + 10
                    cv2.rectangle(frame, (x, label_y - estimated_height),
                                  (x + estimated_width, label_y + 4), (0, 255, 0), -1)
                    # 使用PIL绘制中文
                    self._put_chinese_text(frame, label, (x + 6, label_y - estimated_height + 4),
                                          font_size=font_size, color=(0, 0, 0))
            else:
                # 路人 - 强制高斯模糊打码
                # 扩展模糊区域边界，确保完全覆盖
                expand = int(min(w, h) * 0.15)
                x1 = max(0, x - expand)
                y1 = max(0, y - expand)
                x2 = min(frame.shape[1], x + w + expand)
                y2 = min(frame.shape[0], y + h + expand)
                
                face_roi = frame[y1:y2, x1:x2]
                
                # 使用较大的高斯核进行模糊
                kernel_size = max(31, min(101, int(min(w, h) * 0.3)))
                if kernel_size % 2 == 0:
                    kernel_size += 1  # 确保是奇数
                
                blurred = cv2.GaussianBlur(face_roi, (kernel_size, kernel_size), 30)
                frame[y1:y2, x1:x2] = blurred
                
                # 标注"路人已打码"（使用PIL渲染中文）
                label = "路人(已打码)"
                font_size = 14
                label_y2 = y1 - 8 if y1 > 25 else y2 + 20
                estimated_width = len(label) * font_size + 10
                estimated_height = font_size + 8
                
                cv2.rectangle(frame, (x1, label_y2 - estimated_height),
                              (x1 + estimated_width, label_y2), (0, 0, 255), -1)
                self._put_chinese_text(frame, label, (x1 + 5, label_y2 - estimated_height + 2),
                                      font_size=font_size, color=(255, 255, 255))
        
        return frame
    
    # ==================== 功能3: 阿凡达风格化 ====================
    
    def apply_avatar_effect(self, frame, face_results):
        """
        对组员人脸应用阿凡达风格化特效
        
        效果：
        - 肤色变为蓝青色（纳美人风格）
        - 保留面部细节纹理
        - 添加轻微光晕效果
        
        设计思路：
        - 使用HSV颜色空间调整色调
        - 仅对组员人脸区域处理
        - 使用椭圆掩码实现平滑过渡
        """
        for face in face_results:
            if not face['is_team_member']:
                continue
            
            x, y, w, h = face['box']
            
            # 稍微扩大处理区域
            expand = int(w * 0.15)
            x1 = max(0, x - expand)
            y1 = max(0, y - expand)
            x2 = min(frame.shape[1], x + w + expand)
            y2 = min(frame.shape[0], y + h + expand)
            
            face_roi = frame[y1:y2, x1:x2].copy()
            if face_roi.size == 0:
                continue
            
            # 创建椭圆形渐变掩码，实现平滑边缘过渡
            roi_h, roi_w = face_roi.shape[:2]
            mask = np.zeros((roi_h, roi_w), dtype=np.float32)
            cv2.ellipse(mask, (roi_w // 2, roi_h // 2),
                        (roi_w // 2 - 5, roi_h // 2 - 5),
                        0, 0, 360, 1.0, -1)
            # 高斯模糊掩码边缘
            mask = cv2.GaussianBlur(mask, (15, 15), 10)
            
            # 转换到HSV颜色空间
            hsv = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV).astype(np.float32)
            
            # 调整色调为蓝青色（纳美人肤色）
            # 原肤色在 H=0-20（红色/橙色）附近
            # 目标颜色在 H=90-110（蓝色/青色）
            hsv[:, :, 0] = np.where(
                (hsv[:, :, 0] >= 0) & (hsv[:, :, 0] <= 30),
                95 + hsv[:, :, 0] * 0.5,  # 肤色映射到蓝青色
                hsv[:, :, 0]
            )
            
            # 增强饱和度
            hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.3, 0, 255)
            
            # 略微提高亮度
            hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.05, 0, 255)
            
            # 转换回BGR
            avatar_face = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
            
            # 添加发光效果（轻微高斯模糊叠加）
            glow = cv2.GaussianBlur(avatar_face, (3, 3), 1)
            avatar_face = cv2.addWeighted(avatar_face, 0.85, glow, 0.15, 0)
            
            # 使用掩码混合原始和处理后的区域
            mask_3ch = np.stack([mask] * 3, axis=2)
            blended = face_roi * (1 - mask_3ch) + avatar_face * mask_3ch
            
            frame[y1:y2, x1:x2] = blended.astype(np.uint8)
        
        return frame
    
    # ==================== 功能4: 树木变色 ====================
    
    def detect_and_color_trees(self, frame):
        """
        检测画面中的树木区域并变换为粉红色
        
        检测方法：
        1. HSV颜色空间提取绿色区域
        2. 形态学操作去除噪声
        3. 仅对较大连通区域处理（避免小草等微小物体）
        
        设计思路：
        - 使用HSV颜色空间提取绿色区域（更直观的颜色描述）
        - tree_alpha控制变色透明度（0=原色, 1=完全粉红）
        - 使用cv2.fillPoly填充区域使颜色更均匀
        """
        # 转换到HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # 绿色范围（较宽泛，覆盖不同深浅的绿色）
        lower_green = np.array([30, 40, 30])
        upper_green = np.array([90, 255, 255])
        
        # 创建绿色掩码
        mask = cv2.inRange(hsv, lower_green, upper_green)
        
        # 形态学操作：闭合小孔，去除小噪声
        kernel_close = np.ones((7, 7), np.uint8)
        kernel_open = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_open)
        
        # 找到轮廓
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 创建输出图层
        pink_layer = frame.copy()
        
        for contour in contours:
            area = cv2.contourArea(contour)
            
            # 过滤太小的区域（噪声或小草）
            if area < 500:
                continue
            
            # 填充区域为粉红色
            cv2.drawContours(pink_layer, [contour], -1, (180, 150, 255), -1)
        
        # 与原图混合
        result = cv2.addWeighted(frame, 1 - self.tree_alpha, pink_layer, self.tree_alpha, 0)
        
        return result
    
    # ==================== 功能5: 星星特效 ====================
    
    def _spawn_star(self):
      """
      生成一颗随机星星
      """

      margin = 40

      x = random.randint(margin, self.width - margin)
      y = random.randint(margin, self.height - margin)

      size = random.randint(6, 14)

      # 生命周期
      max_life = random.randint(
          int(self.fps * 1.5),
          int(self.fps * 3)
      )

      return {
          "x": x,
          "y": y,
          "size": size,
          "life": max_life,
          "max_life": max_life
      }
    
    def add_star_effects(self, frame):
      """
      随机生成 + 淡入淡出星星特效
      """

      # 单独图层
      star_layer = np.zeros_like(frame)

      # 每10帧随机生成新星
      if self.frame_index % 10 == 0:

          new_count = random.randint(2, 4)

          for _ in range(new_count):

              if len(self.active_stars) < self.max_stars:
                  self.active_stars.append(
                      self._spawn_star()
                  )

      alive_stars = []

      for star in self.active_stars:

          star["life"] -= 1

          if star["life"] <= 0:
              continue

          alive_stars.append(star)

          age = star["max_life"] - star["life"]

          fade_ratio = age / star["max_life"]

          # -------- 淡入 --------
          if fade_ratio < 0.3:

              brightness = fade_ratio / 0.3

          # -------- 淡出 --------
          elif fade_ratio > 0.7:

              brightness = (1.0 - fade_ratio) / 0.3

          # -------- 最亮阶段 --------
          else:

              brightness = 1.0

          brightness = np.clip(
              brightness,
              0.0,
              1.0
          )

          if brightness < 0.05:
              continue

          self._draw_glowing_star(
              star_layer,
              star["x"],
              star["y"],
              star["size"],
              brightness
          )

          self._draw_cross_flare(
              star_layer,
              star["x"],
              star["y"],
              star["size"],
              brightness
          )

      self.active_stars = alive_stars

      # 加法融合
      frame = cv2.add(frame, star_layer)

      return frame

    def _draw_glowing_star(self, img, cx, cy, size, brightness):
        """
        绘制带光晕发光的五角星（浅红色光晕背景）
        """
        num_layers = 8
        
        for layer in range(num_layers, -1, -1):
            scale = 1.0 + (layer / num_layers) * 0.8
            layer_size = int(size * scale * brightness)
            
            alpha = (1.0 - layer / num_layers) ** 2
            alpha *= brightness
            
            if layer > num_layers * 0.6:
                # 最外层：浅红色光晕背景
                color = (
                    min(255, int(80 * alpha * 0.6)),
                    min(255, int(140 * alpha * 0.5)),
                    min(255, int(255 * alpha * 0.5))
                )
            elif layer > num_layers * 0.2:
                # 中层：暖橙/粉红过渡
                color = (
                    min(255, int(80 * alpha)),
                    min(255, int(180 * alpha)),
                    min(255, int(255 * alpha))
                )
            else:
                # 内层：白色高亮核心
                t = layer / (num_layers * 0.2)
                color = (
                    min(255, int(140 * alpha)),
                    min(255, int((220 + 35 * t) * alpha)),
                    min(255, int((255 + 60 * t) * alpha))
                )
            
            self._draw_star_layer(img, cx, cy, layer_size, color)

    def _draw_star_layer(self, img, cx, cy, size, color):
        """
        绘制单层五角星
        """
        points = []
        for i in range(10):
            angle = i * np.pi / 5 - np.pi / 2
            if i % 2 == 0:
                r = size
            else:
                r = size * 0.55
            px = int(cx + r * np.cos(angle))
            py = int(cy + r * np.sin(angle))
            points.append((px, py))
        
        pts = np.array(points, np.int32)
        cv2.fillPoly(img, [pts], color)

    def _draw_cross_flare(self, img, cx, cy, size, brightness):
        """
        绘制十字星芒效果
        
        原理：
        - 两条互相垂直的细长光线（水平和垂直）
        - 可选：再加上45度对角线光芒（形成米字形）
        - 光芒从中心向两端逐渐变细变淡
        - 星芒长度随闪烁亮度变化
        """
        # 星芒基础长度（与星星大小成比例）
        base_length = size * 4
        
        # 星芒长度随亮度变化：越亮光芒越长
        flare_length = int(base_length * (0.5 + brightness * 0.5))
        
        # 光芒的臂数：4条（十字形）或 8条（米字形）
        # 这里用4条主光芒 + 4条副光芒，形成米字形星芒
        angles = [0, np.pi/4, np.pi/2, np.pi*3/4, np.pi, np.pi*5/4, np.pi*3/2, np.pi*7/4]
        
        for i, angle in enumerate(angles):
            # 主光芒（水平和垂直）更亮更长
            if i % 2 == 0:  # 0°, 90°, 180°, 270° 是主光芒
                current_length = flare_length
                max_alpha = 0.9
                line_width_base = 3
            else:  # 45° 对角线是副光芒，稍短稍淡
                current_length = int(flare_length * 0.5)
                max_alpha = 0.4
                line_width_base = 1.5
            
            # 计算光芒终点
            end_x = int(cx + current_length * np.cos(angle))
            end_y = int(cy + current_length * np.sin(angle))
            
            # 绘制渐变光芒：从中心向外，颜色逐渐变淡
            num_segments = 20  # 将光芒分成多段
            for seg in range(num_segments):
                # 当前段的位置比例
                t_start = seg / num_segments
                t_end = (seg + 1) / num_segments
                
                # 段的起止坐标
                seg_start_x = int(cx + current_length * t_start * np.cos(angle))
                seg_start_y = int(cy + current_length * t_start * np.sin(angle))
                seg_end_x = int(cx + current_length * t_end * np.cos(angle))
                seg_end_y = int(cy + current_length * t_end * np.sin(angle))
                
                # 透明度：从中心到边缘线性衰减，乘上闪烁亮度
                seg_alpha = max_alpha * (1.0 - t_start) * brightness
                
                # 线宽逐渐变细
                seg_width = max(1, int(line_width_base * (1.0 - t_start * 0.7)))
                
                # 颜色：中心白色，边缘偏黄
                if t_start < 0.3:
                    # 靠近中心：亮白
                    color = (
                        min(255, int(180 * seg_alpha)),
                        min(255, int(240 * seg_alpha)),
                        min(255, int(255 * seg_alpha))
                    )
                else:
                    # 远离中心：暖黄色
                    yellow_t = (t_start - 0.3) / 0.7
                    color = (
                        min(255, int(100 * seg_alpha * (1 - yellow_t * 0.4))),
                        min(255, int(220 * seg_alpha * (1 - yellow_t * 0.3))),
                        min(255, int(255 * seg_alpha * (1 - yellow_t * 0.5)))
                    )
                
                # 绘制线段
                cv2.line(img, (seg_start_x, seg_start_y), (seg_end_x, seg_end_y), color, seg_width)
            
            # 在光芒末端加一个小光点
            tip_alpha = max_alpha * 0.3 * brightness
            tip_color = (
                min(255, int(100 * tip_alpha)),
                min(255, int(220 * tip_alpha)),
                min(255, int(255 * tip_alpha))
            )
            cv2.circle(img, (end_x, end_y), 1, tip_color, -1)
        
        # 中心高光点（星芒交汇处最亮）
        center_alpha = brightness
        center_radius = max(1, size // 3)
        
        # 先画稍大的柔和光点
        glow_alpha = center_alpha * 0.5
        glow_color = (
            min(255, int(200 * glow_alpha)),
            min(255, int(240 * glow_alpha)),
            min(255, int(255 * glow_alpha))
        )
        cv2.circle(img, (cx, cy), center_radius + 1, glow_color, -1)
        
        # 再画核心白点
        core_color = (
            min(255, int(240 * center_alpha)),
            min(255, int(255 * center_alpha)),
            min(255, int(255 * center_alpha))
        )
        cv2.circle(img, (cx, cy), center_radius, core_color, -1)
    
    # ==================== 主处理循环 ====================
    
    def process(self, progress_callback=None):
        """
        主处理循环 - 逐帧处理视频
        
        Args:
            progress_callback: 可选的进度回调函数 callback(progress, frame_index)
        
        Returns:
            output_path: 处理后的视频路径
        
        处理流程：
        1. 逐帧读取
        2. 添加水印
        3. 人脸检测与识别（强制：非组员模糊）
        4. 阿凡达特效（可选）
        5. 树木变色（可选）
        6. 星星特效（可选）
        7. 写入输出视频
        """
        print(f"\n[处理] 开始处理视频...")
        print(f"[处理] 总帧数: {self.total_frames}")
        
        frame_count = 0
        total = self.total_frames
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            # 功能1: 添加水印
            frame = self.add_watermark(frame)
            
            # 功能2: 人脸检测与识别（强制功能）
            face_results = self.detect_and_recognize_faces(frame)
            
            # 强制：非组员模糊处理 + 组员框标记
            frame = self.apply_face_processing(frame, face_results)
            
            # 功能3: 阿凡达风格化（可选）
            if self.enable_avatar:
                frame = self.apply_avatar_effect(frame, face_results)
            
            # 功能4: 树木变色（可选）
            if self.enable_tree:
                frame = self.detect_and_color_trees(frame)
            
            # 功能5: 星星特效（可选）
            if self.enable_stars:
                frame = self.add_star_effects(frame)
            
            # 写入输出视频
            self.out.write(frame)
            
            frame_count += 1
            self.frame_index += 1
            
            # 进度回调
            if progress_callback and frame_count % 5 == 0:
                progress = int(frame_count / total * 100)
                progress_callback(progress, frame_count)
        
        # 清理资源
        self.cap.release()
        self.out.release()
        
        print(f"[完成] 共处理 {frame_count} 帧")
        print(f"[输出] {self.output_path}")
        
        return self.output_path
