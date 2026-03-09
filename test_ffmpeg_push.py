import subprocess
import time

# 启动 FFmpeg 推流
def start_ffmpeg_push():
    # 使用 FFmpeg 推送测试视频流
    cmd = [
        'ffmpeg',
        '-re',
        '-f', 'lavfi',
        '-i', 'testsrc=size=1920x1080:rate=30',
        '-c:v', 'libx264',
        '-preset', 'ultrafast',
        '-tune', 'zerolatency',
        '-f', 'rtsp',
        'rtsp://127.0.0.1:8554/live'
    ]
    
    print("启动 FFmpeg 推流...")
    print(f"执行命令: {' '.join(cmd)}")
    
    process = subprocess.Popen(cmd)
    return process

if __name__ == "__main__":
    process = start_ffmpeg_push()
    print("FFmpeg 推流已启动，按 Ctrl+C 停止")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("停止 FFmpeg 推流...")
        process.terminate()
        process.wait()
        print("FFmpeg 推流已停止")
