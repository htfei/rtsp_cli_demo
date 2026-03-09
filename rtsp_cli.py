import socket
import re

def start_rtsp_demo():
    # 配置参数
    server_ip = "127.0.0.1"
    server_port = 8554
    url = f"rtsp://{server_ip}:{server_port}/live"
    
    # 状态变量
    client_socket = None
    cseq = 1
    session_id = None
    control_url = None
    session_state = "init"  # init, prePlay, playing, preRecord, recording
    transport_protocol = "RTP/AVP/TCP"  # 默认传输协议
    interleaved = "0-1"  # 默认交错通道

    def connect():
        """建立TCP连接"""
        nonlocal client_socket, cseq, session_id, control_url, session_state, transport_protocol, interleaved
        try:
            if client_socket:
                try:
                    client_socket.close()
                except:
                    pass
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect((server_ip, server_port))
            cseq = 1
            session_id = None
            control_url = None
            session_state = "init"
            transport_protocol = "RTP/AVP/TCP"  # 默认传输协议
            interleaved = "0-1"  # 默认交错通道
            print("成功连接到服务器")
            return True
        except Exception as e:
            print(f"连接服务器失败: {e}")
            return False

    def send_and_receive(request_text):
        """发送请求并接收响应"""
        nonlocal client_socket
        try:
            print(f"\n>>> 发送请求:\n{request_text.strip()}")
            client_socket.send(request_text.encode())
            response_data = client_socket.recv(2048)
            try:
                # 尝试将响应解码为UTF-8字符串
                response = response_data.decode()
                print(f"\n<<< 收到响应:\n{response.strip()}")
                return response
            except UnicodeDecodeError:
                # 如果解码失败，说明收到的是二进制数据
                print(f"\n<<< 收到二进制数据，长度: {len(response_data)} 字节")
                # 检查是否是RTP数据
                if response_data.startswith(b'$'):
                    channel = ord(response_data[1:2])
                    length = int.from_bytes(response_data[2:4], byteorder='big')
                    print(f"RTP数据: 通道={channel}, 长度={length} 字节")
                return None
        except ConnectionResetError:
            print("错误: 连接被服务器关闭")
            # 尝试重新连接
            if connect():
                print("已重新连接，请重新执行命令")
            return None
        except Exception as e:
            print(f"发送/接收请求时出错: {e}")
            # 尝试重新连接
            if connect():
                print("已重新连接，请重新执行命令")
            return None

    def display_menu():
        """显示菜单"""
        print("\nRTSP 控制菜单:")
        print("1. OPTIONS - 询问服务器支持哪些方法")
        print("2. DESCRIBE - 获取媒体描述信息 (SDP)")
        print("3. SETUP - 协商传输模式")
        print("   3.1 查看当前传输协议")
        print("   3.2 修改传输协议")
        print("4. PLAY - 开始播放")
        print("5. PAUSE - 暂停播放")
        print("6. RECORD - 开始录制")
        print("7. GET_PARAMETER - 获取参数")
        print("8. SET_PARAMETER - 设置参数")
        print("9. TEARDOWN - 关闭会话")
        print("10. 接收RTP数据 (5个包)")
        print("11. 重新连接")
        print("0. 退出")
        print(f"当前状态: {session_state}")
        print(f"当前传输协议: {transport_protocol}")
        choice = input("请选择命令: ")
        return choice

    def handle_option(choice):
        """处理用户选择"""
        nonlocal cseq, session_id, control_url, session_state, transport_protocol, interleaved
        
        if choice == "1":
            # OPTIONS
            options_req = f"OPTIONS {url} RTSP/1.0\r\nCSeq: {cseq}\r\n\r\n"
            send_and_receive(options_req)
            cseq += 1
            
        elif choice == "2":
            # DESCRIBE
            describe_req = f"DESCRIBE {url} RTSP/1.0\r\nCSeq: {cseq}\r\nAccept: application/sdp\r\n\r\n"
            describe_resp = send_and_receive(describe_req)
            if describe_resp:
                # 解析 SDP 中的控制轨迹 (TrackID)
                track_match = re.search(r"a=control:(rtsp://.*/trackID=\d+)", describe_resp)
                if track_match:
                    control_url = track_match.group(1)
                else:
                    # 兼容相对路径写法
                    track_match = re.search(r"a=control:trackID=(\d+)", describe_resp)
                    control_url = f"{url}/trackID={track_match.group(1)}" if track_match else url
                print(f"解析到的控制URL: {control_url}")
            cseq += 1
            
        elif choice == "3":
            # SETUP 子菜单
            print("\nSETUP 子菜单:")
            print("1. 执行 SETUP 命令")
            print("2. 查看当前传输协议")
            print("3. 修改传输协议")
            print("0. 返回主菜单")
            sub_choice = input("请选择: ")
            
            if sub_choice == "1":
                # 执行 SETUP 命令
                if not control_url:
                    print("请先执行 DESCRIBE 命令获取控制URL")
                    return
                setup_req = (f"SETUP {control_url} RTSP/1.0\r\n"
                             f"CSeq: {cseq}\r\n"
                             f"Transport: {transport_protocol};unicast;interleaved={interleaved}\r\n\r\n")
                setup_resp = send_and_receive(setup_req)
                if setup_resp:
                    # 解析 Session ID
                    session_match = re.search(r"Session: ([\w\d]+)", setup_resp)
                    if session_match:
                        session_id = session_match.group(1)
                        session_state = "prePlay"
                        print(f"解析到的Session ID: {session_id}")
                        print("会话状态: prePlay")
                cseq += 1
            
            elif sub_choice == "2":
                # 查看当前传输协议
                print(f"当前传输协议: {transport_protocol}")
                print(f"当前交错通道: {interleaved}")
            
            elif sub_choice == "3":
                # 修改传输协议
                print("\n选择传输协议:")
                print("1. RTP/AVP/TCP (默认)")
                print("2. RTP/AVP (UDP)")
                print("3. RTP/SAVPF (安全RTP)")
                print("4. RTP/AVP/HTTP (HTTP隧道)")
                protocol_choice = input("请选择协议编号: ")
                
                if protocol_choice == "1":
                    transport_protocol = "RTP/AVP/TCP"
                    interleaved = "0-1"
                elif protocol_choice == "2":
                    transport_protocol = "RTP/AVP"
                    interleaved = ""
                elif protocol_choice == "3":
                    transport_protocol = "RTP/SAVPF"
                    interleaved = "0-1"
                elif protocol_choice == "4":
                    transport_protocol = "RTP/AVP/HTTP"
                    interleaved = "0-1"
                else:
                    print("无效选择，使用默认协议")
                    transport_protocol = "RTP/AVP/TCP"
                    interleaved = "0-1"
                
                print(f"已设置传输协议: {transport_protocol}")
            
        elif choice == "4":
            # PLAY
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            if session_state not in ["prePlay", "playing"]:
                print(f"当前状态: {session_state}，无法执行PLAY命令")
                return
            play_req = f"PLAY {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\nRange: npt=0.000-\r\n\r\n"
            play_resp = send_and_receive(play_req)
            if play_resp:
                session_state = "playing"
                print("会话状态: playing")
            cseq += 1
            
        elif choice == "5":
            # PAUSE
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            if session_state != "playing":
                print(f"当前状态: {session_state}，无法执行PAUSE命令")
                return
            pause_req = f"PAUSE {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\n\r\n"
            pause_resp = send_and_receive(pause_req)
            if pause_resp:
                session_state = "prePlay"
                print("会话状态: prePlay")
            cseq += 1
            
        elif choice == "6":
            # RECORD
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            if session_state != "prePlay":
                print(f"当前状态: {session_state}，无法执行RECORD命令")
                print("请先执行PAUSE命令将状态设置为prePlay")
                return
            record_req = f"RECORD {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\nRange: npt=0.000-\r\n\r\n"
            record_resp = send_and_receive(record_req)
            if record_resp:
                session_state = "recording"
                print("会话状态: recording")
            cseq += 1
            
        elif choice == "7":
            # GET_PARAMETER
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            get_param_req = f"GET_PARAMETER {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\n\r\n"
            send_and_receive(get_param_req)
            cseq += 1
            
        elif choice == "8":
            # SET_PARAMETER
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            param_name = input("请输入参数名: ")
            param_value = input("请输入参数值: ")
            set_param_req = f"SET_PARAMETER {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\nContent-Type: text/parameters\r\nContent-Length: {len(f"{param_name}: {param_value}")}\r\n\r\n{param_name}: {param_value}\r\n"
            send_and_receive(set_param_req)
            cseq += 1
            
        elif choice == "9":
            # TEARDOWN
            if not session_id:
                print("请先执行 SETUP 命令获取Session ID")
                return
            teardown_req = f"TEARDOWN {url} RTSP/1.0\r\nCSeq: {cseq}\r\nSession: {session_id}\r\n\r\n"
            teardown_resp = send_and_receive(teardown_req)
            session_id = None
            session_state = "init"
            print("会话状态: init")
            cseq += 1
            
        elif choice == "10":
            # 接收RTP数据
            if session_state != "playing":
                print(f"当前状态: {session_state}，无法接收RTP数据")
                print("请先执行PLAY命令开始播放")
                return
            print("\n--- 开始接收 RTP 数据帧 (前 5 个包示例) ---")
            for _ in range(5):
                try:
                    # RTP over TCP 的标识符是 '$' (0x24)
                    magic_symbol = client_socket.recv(1)
                    if magic_symbol == b'$':
                        channel = ord(client_socket.recv(1))
                        length = int.from_bytes(client_socket.recv(2), byteorder='big')
                        payload = client_socket.recv(length)
                        print(f"收到数据包: 通道={channel}, 长度={length} 字节")
                except Exception as e:
                    print(f"接收数据时出错: {e}")
                    # 尝试重新连接
                    connect()
                    break
        elif choice == "11":
            # 重新连接
            connect()
        
    # 初始化连接
    connect()
    
    # 主循环
    while True:
        choice = display_menu()
        if choice == "0":
            break
        handle_option(choice)
    
    # 关闭连接
    if client_socket:
        try:
            client_socket.close()
            print("连接已关闭")
        except:
            pass

if __name__ == "__main__":
    start_rtsp_demo()