import socket
import time
import sys

class RTSPPublisher:
    def __init__(self, server_ip="127.0.0.1", server_port=8554, stream_path="live"):
        self.server_ip = server_ip
        self.server_port = server_port
        self.stream_path = stream_path
        self.url = f"rtsp://{server_ip}:{server_port}/{stream_path}"
        self.client_socket = None
        self.session_id = None
        self.cseq = 1
        self.rtp_port = 8000
        self.rtcp_port = 8001
    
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
        response = self.client_socket.recv(2048).decode()
        print(f"\n<<< 收到响应:\n{response.strip()}")
        return response
    
    def setup_stream(self):
        """设置流"""
        # 1. OPTIONS
        options_req = f"OPTIONS {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\n\r\n"
        self.send_request(options_req)
        self.cseq += 1
        
        # 2. ANNOUNCE (发送SDP描述)
        sdp = ("v=0\r\no=- 12345 12345 IN IP4 127.0.0.1\r\ns=RTSP Publisher\r\nc=IN IP4 127.0.0.1\r\nt=0 0\r\n" 
               "m=video 0 RTP/AVP 96\r\na=rtpmap:96 H264/90000\r\na=control:trackID=0\r\n")
        announce_req = (f"ANNOUNCE {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\n" 
                       f"Content-Type: application/sdp\r\nContent-Length: {len(sdp)}\r\n\r\n{sdp}")
        self.send_request(announce_req)
        self.cseq += 1
        
        # 3. SETUP
        setup_req = (f"SETUP {self.url}/trackID=0 RTSP/1.0\r\nCSeq: {self.cseq}\r\n" 
                    f"Transport: RTP/AVP/TCP;mode=record;unicast;interleaved=0-1\r\n\r\n")
        setup_resp = self.send_request(setup_req)
        self.cseq += 1
        
        # 解析Session ID
        import re
        session_match = re.search(r"Session: ([\w\d]+)", setup_resp)
        if session_match:
            self.session_id = session_match.group(1)
            print(f"获取到Session ID: {self.session_id}")
            return True
        else:
            print("未获取到Session ID")
            return False
    
    def start_streaming(self):
        """开始推流"""
        if not self.session_id:
            print("请先执行setup_stream()")
            return False
        
        # 4. RECORD
        record_req = f"RECORD {self.url} RTSP/1.0\r\nCSeq: {self.cseq}\r\nSession: {self.session_id}\r\nRange: npt=0.000-\r\n\r\n"
        self.send_request(record_req)
        self.cseq += 1
        
        print("开始推流...")
        print("按 Ctrl+C 停止推流")
        
        try:
            # 模拟推送RTP数据
            packet_count = 0
            # 初始化RTP参数
            sequence_number = 0
            timestamp = 0
            ssrc = 0x12345678
            
            while True:
                # 构建RTP包
                # RTP over TCP格式: $ + 通道 + 长度(2字节) + RTP头部(12字节) + H.264数据
                channel = 0
                # 模拟H.264数据 (更小的payload)
                h264_payload = b'\x00\x00\x00\x01' + b'\x67' + b'\x42\x00\x1e\x96\x1a\x00\x00\x03\x00\x01'
                
                # 构建RTP头部
                # 版本(2) + 填充(0) + 扩展(0) + CSRC计数(0)
                version = 2
                padding = 0
                extension = 0
                csrc_count = 0
                header_first_byte = (version << 6) | (padding << 5) | (extension << 4) | csrc_count
                
                # 标记(0) + 负载类型(96 - H.264)
                marker = 0
                payload_type = 96
                header_second_byte = (marker << 7) | payload_type
                
                # 序列号
                sequence = sequence_number % 65536
                
                # 时间戳 (90kHz时钟)
                timestamp += 3000  # 30fps
                
                # SSRC
                ssrc_value = ssrc
                
                # 构建RTP头部
                rtp_header = bytearray()
                rtp_header.append(header_first_byte)
                rtp_header.append(header_second_byte)
                rtp_header.extend(sequence.to_bytes(2, 'big'))
                rtp_header.extend(timestamp.to_bytes(4, 'big'))
                rtp_header.extend(ssrc_value.to_bytes(4, 'big'))
                
                # 完整的RTP包
                full_payload = rtp_header + h264_payload
                length = len(full_payload)
                rtp_packet = b'$' + channel.to_bytes(1, 'big') + length.to_bytes(2, 'big') + full_payload
                
                # 打印RTP包信息
                if packet_count % 10 == 0:
                    print(f"RTP包长度: {len(rtp_packet)} 字节")
                    print(f"RTP头部: {rtp_header}")
                    print(f"RTP头部前2字节: {rtp_header[:2]}")
                    print(f"payload type: {payload_type}")
                
                # 发送RTP包
                print(f"尝试发送RTP包，长度: {len(rtp_packet)} 字节")
                print(f"RTP包内容: {rtp_packet}")
                try:
                    sent_bytes = self.client_socket.send(rtp_packet)
                    print(f"发送成功，发送了 {sent_bytes} 字节")
                    if sent_bytes == len(rtp_packet):
                        packet_count += 1
                        sequence_number += 1
                        if packet_count % 10 == 0:
                            print(f"成功发送 {packet_count} 个RTP包，每个包 {len(rtp_packet)} 字节" + ' ' * 20, end='\r')
                    else:
                        print(f"发送失败，只发送了 {sent_bytes} 字节，总共需要发送 {len(rtp_packet)} 字节")
                except Exception as e:
                    print(f"发送RTP包时出错: {e}")
                

                
                # 模拟帧率
                time.sleep(0.033)  # 约30fps
                
        except KeyboardInterrupt:
            print("\n停止推流")
            self.stop_streaming()
    
    def stop_streaming(self):
        """停止推流"""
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
    print("RTSP推流模拟工具")
    print("模拟摄像头推流到RTSP服务器")
    print("=" * 50)
    
    publisher = RTSPPublisher()
    
    if publisher.connect():
        if publisher.setup_stream():
            publisher.start_streaming()
        else:
            publisher.stop_streaming()

if __name__ == "__main__":
    main()
