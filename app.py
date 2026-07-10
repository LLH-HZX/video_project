"""
Flask 后端服务
提供视频上传、特效处理和下载功能

启动方式：
    python app.py
    或
    flask run --host=0.0.0.0 --port=5000

API接口：
    POST /api/upload  - 上传视频并处理
    GET  /api/download/<filename> - 下载处理后的视频
    GET  /api/status/<task_id> - 查询处理进度
"""

import os
import sys
import uuid
import json
import shutil
import threading
from datetime import datetime

from flask import Flask, request, jsonify, render_template, send_file, make_response
from werkzeug.utils import secure_filename

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.video_processor import VideoEffectsProcessor

# ==================== Flask应用配置 ====================

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 最大上传500MB
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
app.config['OUTPUT_FOLDER'] = os.path.join(os.path.dirname(__file__), 'outputs')

# 确保目录存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

# 处理任务状态存储
tasks = {}


# ==================== 路由定义 ====================

@app.route('/')
def index():
    """首页 - 渲染前端页面"""
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_video():
    """
    视频上传和处理接口
    
    请求参数（form-data）:
        - video: 视频文件（必需）
        - enable_avatar: 是否启用阿凡达特效 (true/false)
        - enable_tree: 是否启用树木变色 (true/false)
        - enable_stars: 是否启用星星特效 (true/false)
        - tree_alpha: 树木透明度 (0.0 ~ 1.0)
    
    返回:
        JSON: { success: bool, task_id: str, message: str }
    """
    if 'video' not in request.files:
        return jsonify({'success': False, 'message': '未找到视频文件'}), 400
    
    file = request.files['video']
    
    if file.filename == '':
        return jsonify({'success': False, 'message': '文件名为空'}), 400
    
    # 检查文件类型
    allowed_extensions = {'mp4', 'avi', 'mov', 'webm', 'mkv', 'flv'}
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    
    if ext not in allowed_extensions:
        return jsonify({
            'success': False,
            'message': f'不支持的视频格式: .{ext}，支持的格式: {", ".join(allowed_extensions)}'
        }), 400
    
    # 生成任务ID和文件路径
    task_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    safe_filename = secure_filename(file.filename)
    input_filename = f"{timestamp}_{task_id}_{safe_filename}"
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], input_filename)
    
    output_filename = f"processed_{task_id}.mp4"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
    
    # 保存上传的视频
    file.save(input_path)
    print(f"[上传] 视频已保存: {input_path}")
    
    # 读取特效参数
    enable_avatar = request.form.get('enable_avatar', 'false').lower() == 'true'
    enable_tree = request.form.get('enable_tree', 'false').lower() == 'true'
    enable_stars = request.form.get('enable_stars', 'false').lower() == 'true'
    
    try:
        tree_alpha = float(request.form.get('tree_alpha', '0.7'))
        tree_alpha = max(0.0, min(1.0, tree_alpha))
    except ValueError:
        tree_alpha = 0.7
    
    # 人脸编码文件路径
    encodings_path = os.path.join(
        os.path.dirname(__file__), 'models', 'team_face_encodings.pkl'
    )
    
    # 记录任务状态
    tasks[task_id] = {
        'status': 'processing',
        'progress': 0,
        'input_path': input_path,
        'output_path': output_path,
        'output_filename': output_filename,
        'enable_avatar': enable_avatar,
        'enable_tree': enable_tree,
        'enable_stars': enable_stars,
        'tree_alpha': tree_alpha,
        'message': '正在初始化...'
    }
    
    # 异步处理视频
    def process_task():
        try:
            task = tasks[task_id]
            
            def progress_callback(progress, frame_count):
                task['progress'] = progress
                task['message'] = f'正在处理第 {frame_count} 帧...'
            
            processor = VideoEffectsProcessor(
                input_path=input_path,
                output_path=output_path,
                encodings_path=encodings_path,
                enable_avatar=enable_avatar,
                enable_tree=enable_tree,
                enable_stars=enable_stars,
                tree_alpha=tree_alpha
            )
            
            processor.process(progress_callback=progress_callback)
            
            task['status'] = 'completed'
            task['progress'] = 100
            task['message'] = '处理完成'
            
            print(f"[完成] 任务 {task_id} 处理完成")
            
        except Exception as e:
            task = tasks[task_id]
            task['status'] = 'failed'
            task['message'] = str(e)
            print(f"[错误] 任务 {task_id} 失败: {e}")
    
    thread = threading.Thread(target=process_task, daemon=True)
    thread.start()
    
    return jsonify({
        'success': True,
        'task_id': task_id,
        'message': '视频已上传，开始处理',
        'params': {
            'enable_avatar': enable_avatar,
            'enable_tree': enable_tree,
            'enable_stars': enable_stars,
            'tree_alpha': tree_alpha
        }
    })


@app.route('/api/status/<task_id>')
def get_task_status(task_id):
    """
    查询处理进度
    
    返回:
        JSON: { status: str, progress: int, message: str }
    """
    if task_id not in tasks:
        return jsonify({'success': False, 'message': '任务不存在'}), 404
    
    task = tasks[task_id]
    return jsonify({
        'success': True,
        'status': task['status'],
        'progress': task['progress'],
        'message': task['message']
    })


@app.route('/api/download/<task_id>')
def download_video(task_id):
    """
    下载处理后的视频
    
    返回:
        视频文件流
    """
    if task_id not in tasks:
        return jsonify({'success': False, 'message': '任务不存在'}), 404
    
    task = tasks[task_id]
    
    if task['status'] != 'completed':
        return jsonify({'success': False, 'message': '视频尚未处理完成'}), 400
    
    output_path = task['output_path']
    
    if not os.path.exists(output_path):
        return jsonify({'success': False, 'message': '输出文件不存在'}), 404
    
    # 获取文件大小
    file_size = os.path.getsize(output_path)
    file_size_mb = file_size / (1024 * 1024)
    
    print(f"[下载] {output_path} ({file_size_mb:.1f} MB)")
    
    # 发送文件
    response = make_response(send_file(
        output_path,
        mimetype='video/mp4',
        as_attachment=True,
        download_name=f"processed_{task_id}.mp4"
    ))
    
    # 设置响应头，解决大文件下载问题
    response.headers['Content-Length'] = file_size
    response.headers['Accept-Ranges'] = 'bytes'
    
    return response


@app.route('/api/preview/<task_id>')
def preview_video(task_id):
    """
    预览处理后的视频（在线播放，不下载）
    
    返回:
        视频文件流（inline显示）
    """
    if task_id not in tasks:
        return jsonify({'success': False, 'message': '任务不存在'}), 404
    
    task = tasks[task_id]
    
    if task['status'] != 'completed':
        return jsonify({'success': False, 'message': '视频尚未处理完成'}), 400
    
    output_path = task['output_path']
    
    if not os.path.exists(output_path):
        return jsonify({'success': False, 'message': '输出文件不存在'}), 404
    
    return send_file(output_path, mimetype='video/mp4')


@app.route('/api/health')
def health_check():
    """健康检查接口"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'tasks_active': len([t for t in tasks.values() if t['status'] == 'processing'])
    })


# ==================== 错误处理 ====================

@app.errorhandler(413)
def too_large(e):
    """文件过大错误处理"""
    return jsonify({
        'success': False,
        'message': '文件大小超过限制（最大500MB）'
    }), 413


@app.errorhandler(500)
def server_error(e):
    """服务器内部错误"""
    return jsonify({
        'success': False,
        'message': '服务器内部错误，请稍后重试'
    }), 500


# ==================== 启动应用 ====================

if __name__ == '__main__':
    print("=" * 60)
    print("视频特效处理系统 - Web服务")
    print("=" * 60)
    print(f"访问地址: http://127.0.0.1:5000")
    print(f"上传目录: {app.config['UPLOAD_FOLDER']}")
    print(f"输出目录: {app.config['OUTPUT_FOLDER']}")
    print("=" * 60)
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True,
        threaded=True  # 支持多线程处理
    )
