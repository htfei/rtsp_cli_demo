这份文档将指导你通过 **方案 A（Python + MediaMTX）** 搭建一个完整的 RTSP 实验环境。这种架构模拟了工业级监控系统（摄像头 -> 流媒体服务器 -> 客户端）的标准工作流。

---

# RTSP 协议开发与学习实验指南

## 1. 实验架构图

在该方案中，各组件分工明确，互不干扰，是最稳定的开发环境。

* **推流端 (Producer):** `rtsp_publisher.py`。Python 脚本，模拟摄像头，将模拟的 H.264 数据推送到服务器。
* **服务端 (Server):** MediaMTX。负责中转流，维护 RTSP 会话状态（Session、CSeq 等）。
* **客户端 (Consumer):** `rtsp_player.py`。Python 脚本，负责发起握手、解析 SDP 并接收二进制 RTP 数据。

---

## 2. 环境搭建步骤

### 第一步：启动 RTSP 服务器 (MediaMTX)

1. 从 [MediaMTX GitHub](https://github.com/bluenviron/mediamtx/releases) 下载对应系统的版本。
2. 解压并直接运行可执行文件（如 `mediamtx.exe` 或 `./mediamtx`）。
3. **注意：** 服务器默认监听 **8554** (RTSP), **1935** (RTMP), **8888** (HLS)。

### 第二步：运行 Python 推流脚本

打开一个新的终端，运行以下命令模拟一个“永远在线”的摄像头：

```bash
python rtsp_publisher.py

```

该脚本将：
* 连接到 RTSP 服务器
* 发送 OPTIONS、ANNOUNCE、SETUP 请求
* 发送 RECORD 请求开始推流
* 模拟发送 H.264 格式的 RTP 数据
* 按 Ctrl+C 停止推流

### 第三步：运行 Python 拉流脚本

打开另一个新的终端，运行以下命令模拟播放器：

```bash
python rtsp_player.py

```

该脚本将：
* 连接到 RTSP 服务器
* 发送 OPTIONS、DESCRIBE、SETUP 请求
* 发送 PLAY 请求开始拉流
* 接收 RTP 数据（10秒）
* 自动执行 PAUSE、GET_PARAMETER、SET_PARAMETER、TEARDOWN 操作

---

## 3. RTSP 协议核心交互流程

### 推流流程（rtsp_publisher.py）

| 步骤 | 方法 | 关键字段 (Header) | 目的 |
| --- | --- | --- | --- |
| **1** | `OPTIONS` | `CSeq: 1` | 确认双向通信正常。 |
| **2** | `ANNOUNCE` | `Content-Type: application/sdp` | 发送媒体描述信息（SDP）。 |
| **3** | `SETUP` | `Transport: RTP/AVP/TCP;mode=record;interleaved=0-1` | 协商传输通道，指定推流模式。 |
| **4** | `RECORD` | `Session: [ID]` | 携带服务器分配的 Session ID，开始推流。 |
| **5** | `DATA` | `$` 开头的二进制块 | 发送封装好的 RTP 报文（含 H.264 数据）。 |
| **6** | `TEARDOWN` | `Session: [ID]` | 关闭会话。 |

### 拉流流程（rtsp_player.py）

| 步骤 | 方法 | 关键字段 (Header) | 目的 |
| --- | --- | --- | --- |
| **1** | `OPTIONS` | `CSeq: 1` | 确认双向通信正常。 |
| **2** | `DESCRIBE` | `Accept: application/sdp` | 获取媒体描述信息（SDP）。 |
| **3** | `SETUP` | `Transport: RTP/AVP/TCP;mode=play;interleaved=0-1` | 协商传输通道，指定拉流模式。 |
| **4** | `PLAY` | `Session: [ID]` | 携带服务器分配的 Session ID，开始拉流。 |
| **5** | `DATA` | `$` 开头的二进制块 | 接收封装好的 RTP 报文（含 H.264 数据，持续 10 秒）。 |
| **6** | `PAUSE` | `Session: [ID]` | 暂停播放。 |
| **7** | `GET_PARAMETER` | `Session: [ID]` | 获取服务器参数。 |
| **8** | `SET_PARAMETER` | `Session: [ID]` | 设置服务器参数。 |
| **9** | `TEARDOWN` | `Session: [ID]` | 关闭会话。 |

---

## 4. 技术特点

### A. 传输协议

- **RTP/AVP/TCP**: 使用 TCP 协议传输 RTP 数据，适合网络环境较差的情况
- **交错模式**: 使用 interleaved=0-1 在同一 TCP 连接中传输控制信息和数据
- **模式区分**: 推流使用 mode=record，拉流使用 mode=play

### B. 数据处理

- **模拟 H.264 数据**: 推流脚本发送模拟的 H.264 格式数据
- **实时显示**: 推流和拉流脚本在同一行上实时更新 RTP 包数量
- **自动流程**: 拉流脚本在 10 秒后自动执行完整的 RTSP 操作序列
- **RTP 包格式修正**: 推流脚本发送的 RTP 包包含完整的 RTP 头部和 H.264 数据
- **测试脚本**: 新增 `test_ffmpeg_push.py` 脚本，使用 FFmpeg 推流进行测试

### C. 错误处理

- **连接管理**: 自动处理连接重置错误
- **状态管理**: 跟踪 RTSP 会话状态，确保命令在正确的状态下执行
- **异常捕获**: 捕获并处理网络异常

---

## 5. 调试与观察技巧

### A. 使用 Wireshark 深度解析

在运行脚本时，打开 Wireshark 并捕获 `Loopback` 接口（或 `127.0.0.1`）：

* **过滤器：** `rtsp`
* **右键点击报文：** 选择 `Follow -> TCP Stream`。
* **现象：** 你能清晰地看到 ASCII 文本形式的请求，以及紧随其后的乱码二进制数据（RTP 流）。

### B. 观察脚本输出

- **推流脚本**: 实时显示已发送的 RTP 包数量
- **拉流脚本**: 实时显示已接收的 RTP 包数量，并在 3 秒后自动执行后续操作
- **服务器日志**: MediaMTX 服务器会显示连接和会话的详细信息

---

## 6. 下一步建议

一旦你成功运行了这些脚本，可以尝试进阶任务：

1. **解析 RTP Header**: 提取出 12 字节的 RTP 头，打印出 `Sequence Number`，看是否有丢包。
2. **H.264 提取**: RTP Payload 中包含了 NALU。尝试将这些数据写入 `.h264` 文件，看是否能用 VLC 直接打开播放。
3. **使用测试脚本**: 运行 `test_ffmpeg_push.py` 脚本，使用 FFmpeg 推流进行测试，验证拉流脚本能否接收真实的 RTP 包。
4. **扩展功能**: 添加对音频流的支持，实现完整的音视频推流和拉流。
5. **优化性能**: 提高推流和拉流的效率，支持更高的码率和分辨率。

这些脚本为你提供了一个基础的 RTSP 协议实现，你可以在此基础上进行扩展和优化，以满足更复杂的应用场景。