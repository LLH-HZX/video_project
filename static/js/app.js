/**
 * 视频特效处理系统 - 前端交互脚本
 * 功能：拖拽上传、参数控制、异步处理、下载
 */

let taskId = null;
let pollTimer = null;

// ==================== 初始化 ====================

document.addEventListener('DOMContentLoaded', () => {
    initUpload();
});

// ==================== 拖拽上传 ====================

function initUpload() {
    const uploadZone = document.getElementById('uploadZone');
    const videoInput = document.getElementById('videoInput');

    // 点击上传
    uploadZone.addEventListener('click', () => videoInput.click());
    videoInput.addEventListener('change', (e) => {
        if (e.target.files[0]) handleFile(e.target.files[0]);
    });

    // 拖拽上传
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragover');
    });
    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('dragover');
    });
    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');
        const file = e.dataTransfer.files[0];
        if (file && file.type.startsWith('video/')) {
            handleFile(file);
        } else {
            alert('请拖入视频文件！');
        }
    });
}

function handleFile(file) {
    // 更新文件信息
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileSize').textContent = formatSize(file.size);
    document.getElementById('fileInfo').style.display = 'flex';

    // 显示原始视频预览
    const video = document.getElementById('originalVideo');
    video.src = URL.createObjectURL(file);
    document.getElementById('originalPreview').style.display = 'block';

    // 隐藏之前的结果
    document.getElementById('resultBox').style.display = 'none';
    document.getElementById('progressBox').style.display = 'none';

    // 启用处理按钮
    document.getElementById('processBtn').disabled = false;
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
}

// ==================== 特效选项 ====================

function toggleTreeAlpha() {
    const enabled = document.getElementById('enableTree').checked;
    document.getElementById('treeAlphaGroup').style.display = enabled ? 'block' : 'none';
}

function updateTreeAlpha() {
    const value = document.getElementById('treeAlpha').value;
    document.getElementById('treeAlphaValue').textContent = value + '%';
}

// ==================== 视频处理 ====================

async function startProcess() {
    const videoInput = document.getElementById('videoInput');
    if (!videoInput.files || !videoInput.files[0]) {
        alert('请先上传视频文件');
        return;
    }

    const file = videoInput.files[0];
    const formData = new FormData();
    formData.append('video', file);

    // 读取特效选项
    const enableAvatar = document.getElementById('enableAvatar').checked;
    const enableTree = document.getElementById('enableTree').checked;
    const enableStars = document.getElementById('enableStars').checked;
    const treeAlpha = enableTree ? parseInt(document.getElementById('treeAlpha').value) / 100 : 0.7;

    formData.append('enable_avatar', enableAvatar);
    formData.append('enable_tree', enableTree);
    formData.append('enable_stars', enableStars);
    formData.append('tree_alpha', treeAlpha);

    // 显示进度条
    document.getElementById('progressBox').style.display = 'block';
    document.getElementById('resultBox').style.display = 'none';
    document.getElementById('processBtn').disabled = true;
    document.getElementById('processBtn').innerHTML = '<span class="spinner"></span> 处理中...';

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            taskId = data.task_id;
            console.log('任务已创建:', taskId, data.params);

            // 开始轮询进度
            pollProgress();
        } else {
            alert('上传失败: ' + data.message);
            resetButton();
        }
    } catch (error) {
        console.error('上传错误:', error);
        alert('上传失败，请检查网络连接');
        resetButton();
    }
}

function pollProgress() {
    if (!taskId) return;

    fetch(`/api/status/${taskId}`)
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                updateProgress(data.progress, data.message);

                if (data.status === 'completed') {
                    // 处理完成
                    finishProcessing();
                } else if (data.status === 'failed') {
                    alert('处理失败: ' + data.message);
                    resetButton();
                } else {
                    // 继续轮询
                    pollTimer = setTimeout(pollProgress, 1000);
                }
            }
        })
        .catch(error => {
            console.error('轮询错误:', error);
            pollTimer = setTimeout(pollProgress, 2000);
        });
}

function updateProgress(progress, message) {
    document.getElementById('progressFill').style.width = progress + '%';
    document.getElementById('progressPercent').textContent = progress + '%';
    document.getElementById('progressMessage').textContent = message;
}

function finishProcessing() {
    document.getElementById('progressFill').style.width = '100%';
    document.getElementById('progressPercent').textContent = '100%';
    document.getElementById('progressMessage').textContent = '处理完成！';

    // 显示处理结果
    const resultVideo = document.getElementById('resultVideo');
    resultVideo.src = `/api/preview/${taskId}?t=${Date.now()}`;
    resultVideo.load();
    document.getElementById('resultBox').style.display = 'block';
    document.getElementById('progressBox').style.display = 'none';

    resetButton();
}

function resetButton() {
    document.getElementById('processBtn').disabled = false;
    document.getElementById('processBtn').innerHTML = '🚀 开始处理视频';
}

// ==================== 下载 ====================

function downloadVideo() {
    if (!taskId) return;
    window.open(`/api/download/${taskId}`, '_blank');
}

// ==================== 重置 ====================

function resetAll() {
    taskId = null;
    if (pollTimer) clearTimeout(pollTimer);

    document.getElementById('originalVideo').src = '';
    document.getElementById('resultVideo').src = '';
    document.getElementById('originalPreview').style.display = 'none';
    document.getElementById('resultBox').style.display = 'none';
    document.getElementById('progressBox').style.display = 'none';
    document.getElementById('fileInfo').style.display = 'none';
    document.getElementById('processBtn').disabled = false;
    document.getElementById('processBtn').innerHTML = '🚀 开始处理视频';
    document.getElementById('videoInput').value = '';
}
