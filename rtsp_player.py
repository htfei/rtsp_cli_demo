import socket
import re
import time

class RTSPPlayer:
    def __init__(self, server_ip="127.0.0.1", server_port=8554, stream_path="live"):
        self.server_ip = server_ip
        self.server_port = server_port
        self.stream_path = stream_path
        self.url = f"rtsp://{server_ip}:{server_port}/{stream_path}"
        self.client_socket = None
        self.session_id = None
        self.control_url = None
        self.cseq = 1
    
    def connect(self):
        """建立TCP连接"""
        try:
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.connect((self.server_ip, self.server_port))
            print(f"成功连接到RTSP服务器: {self.server_ip}:{self.server_port}")
            return True
        except Exception as e:
            print(f"连接服务器失败: {e}")
            return False
    
    def send_request(self, request):
        """发送RTSP请求"""
        print(f"\n>>> 发送请求:\n{request.strip()}")
        self.client_socket.send(request.encode())
        response_data = self.client_socket.recv(2048)
        try:
            response = response_data.decode()
            print(f"\n<<< 收到响应:\n{response.strip()}")
            return response
        except UnicodeDecodeError:
            # 收到二进制数据
            print(f"\n<<< 收到二进制数据，长度: {len(response_data)} 字节")
            if response_data.startswith(b'$'):
                channel = ord(response_data[1:2])
                length = int.from_bytes(response_data[2:4], byteorder='big')
                print(f"RTP数据: 通道={channel}, 长度={length} 字节")
            return None
    
    def setup_stream(self):
        """设置流"""
        # 1. OPTIONS
        options_req = f"OPTIONS {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\n\r\n"
        self.send_request(options_req)
        self.cseq += 1
        
        # 2. DESCRIBE
        describe_req = f"DESCRIBE {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nAccept: application/sdp\r\n\r\n"
        describe_resp = self.send_request(describe_req)
        self.cseq += 1
        
        # 解析SDP
        if describe_resp:
            # 解析控制URL
            track_match = re.search(r"a=control:(rtsp://.*/trackID=\d+)", describe_resp)
            if track_match:
                self.control_url = track_match.group(1)
            else:
                # 兼容相对路径
                track_match = re.search(r"a=control:trackID=(\d+)", describe_resp)
                self.control_url = f"{self.url}/trackID={track_match.group(1)}" if track_match else self.url
            print(f"解析到的控制URL: {self.control_url}")
        else:
            print("未收到DESCRIBE响应")
            return False
        
        # 3. SETUP
        setup_req = (f"SETUP {self.control_url} RTSP/1.0\r\n" 
                    f"CSeq: {self.cseq}\r\n" 
                    f"Transport: RTP/AVP/TCP;mode=play;unicast;interleaved=0-1\r\n\r\n")
        setup_resp = self.send_request(setup_req)
        self.cseq += 1
        
        # 解析Session ID
        if setup_resp:
            session_match = re.search(r"Session: ([\w\d]+)", setup_resp)
            if session_match:
                self.session_id = session_match.group(1)
                print(f"获取到Session ID: {self.session_id}")
                return True
            else:
                print("未获取到Session ID")
                return False
        else:
            print("未收到SETUP响应")
            return False
    
    def start_playing(self):
        """开始播放"""
        if not self.session_id:
            print("请先执行setup_stream()")
            return False
        
        # 4. PLAY
        play_req = f"PLAY {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\nRange: npt=0.000-\r\n\r\n"
        play_resp = self.send_request(play_req)
        self.cseq += 1
        
        print("开始播放...")
        print("3秒后自动执行PAUSE、GET_PARAMETER、SET_PARAMETER、TEARDOWN")
        
        try:
            # 接收RTP数据
            packet_count = 0
            start_time = time.time()
            print("开始接收RTP数据...")
            print(f"当前时间: {time.time()}")
            print(f"开始时间: {start_time}")
            
            # 设置socket超时，以便在3秒后能够退出循环
            self.client_socket.settimeout(0.1)
            
            while True:
                # 检查是否已经播放了3秒
                current_time = time.time()
                elapsed_time = current_time - start_time
                print(f"当前时间: {current_time}, 已用时间: {elapsed_time}")
                if elapsed_time >= 3:
                    print("\n3秒已到，开始执行后续操作...")
                    break
                
                # 阻塞接收数据，带超时
                try:
                    print("尝试接收数据...")
                    data = self.client_socket.recv(4096)  # 增加缓冲区大小
                    print(f"成功接收数据，长度: {len(data)} 字节")
                    if data:
                        print(f"数据前20字节: {data[:20]}")
                        print(f"数据后20字节: {data[-20:]}")
                        if data.startswith(b'$'):
                            # RTP over TCP格式
                            channel = ord(data[1:2])
                            length = int.from_bytes(data[2:4], byteorder='big')
                            print(f"RTP包长度字段: {length}")
                            print(f"数据总长度: {len(data)}")
                            if len(data) >= 4 + length:
                                payload = data[4:4+length]
                                packet_count += 1
                                print(f"收到RTP包: 通道={channel}, 长度={length} 字节, 总数={packet_count}")
                                print(f"RTP头部前12字节: {payload[:12]}")
                                if packet_count % 10 == 0:
                                    print(f"已接收 {packet_count} 个RTP包" + ' ' * 20, end='\r')
                            else:
                                print(f"RTP包不完整: 数据长度={len(data)}, 预期长度={4+length}")
                        else:
                            # 尝试解析为RTSP响应
                            try:
                                response = data.decode()
                                print(f"收到RTSP响应:\n{response.strip()}")
                            except Exception as e:
                                print(f"收到未知数据，长度: {len(data)} 字节, 错误: {e}")
                except socket.timeout:
                    # 超时，继续循环
                    print("接收超时，继续循环...")
                    pass
                except ConnectionResetError:
                    print("连接被重置")
                    break
                except Exception as e:
                    print(f"接收数据时出错: {e}")
        
        except KeyboardInterrupt:
            print("\n停止播放")
        
        finally:
            # 恢复socket为阻塞模式
            self.client_socket.setblocking(True)
        
        # 执行PAUSE
        print("\n执行PAUSE命令...")
        pause_req = f"PAUSE {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\n\r\n"
        pause_resp = self.send_request(pause_req)
        self.cseq += 1
        
        # 执行GET_PARAMETER
        print("\n执行GET_PARAMETER命令...")
        get_param_req = f"GET_PARAMETER {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\n\r\n"
        get_param_resp = self.send_request(get_param_req)
        self.cseq += 1
        
        # 执行SET_PARAMETER
        print("\n执行SET_PARAMETER命令...")
        param_name = "test-param"
        param_value = "test-value"
        set_param_req = f"SET_PARAMETER {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\nContent-Type: text/parameters\r\nContent-Length: {len(f"{param_name}: {param_value}")}\r\n\r\n{param_name}: {param_value}\r\n"
        set_param_resp = self.send_request(set_param_req)
        self.cseq += 1
        
        # 执行TEARDOWN
        print("\n执行TEARDOWN命令...")
        self.stop_playing()
    
    def stop_playing(self):
        """停止播放"""
        if self.session_id:
            # 5. TEARDOWN
            teardown_req = f"TEARDOWN {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\n\r\n"
            self.send_request(teardown_req)
            self.cseq += 1
            self.session_id = None
        
        if self.client_socket:
            try:
                self.client_socket.close()
                print("连接已关闭")
            except:
                pass

def main():
    print("RTSP拉流模拟工具")
    print("模拟播放器从RTSP服务器拉流")
    print("=" * 50)
    
    player = RTSPPlayer()
    
    if player.connect():
        if player.setup_stream():
            player.start_playing()
        else:
            player.stop_playing()

if __name__ == "__main__":
    main()
