"""teleop_receiver.py  -  집 PC에서 실행 (pixi 환경)
노트북이 UDP로 보내는 조종기 모터 값을 받아 각도로 바꾸고 /so101/joint_command 로 발행한다.

사용 (E:\\ros_ws\\jazzy_ws 에서):
  pixi run python E:\\robotics_gimal\\r4\\teleop_receiver.py
- 영점/부호는 같은 폴더 teleop_calib.json 에서 읽고, 파일을 고쳐 저장하면 실행 중에 바로 반영
- 모드 분리: /so101/joint_command 를 이미 다른 노드(so101_waypoint 등)가 발행 중이면 실행 거부
- 0.5초 이상 신호가 끊기면 발행을 멈춤 (팔은 마지막 자세 유지)
- 모든 수신값을 r4_log.csv 에 기록 (보고서 증빙용)
"""
import json, math, os, socket, sys, time
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
HERE = os.path.dirname(os.path.abspath(__file__))
CALIB = os.path.join(HERE, 'teleop_calib.json')
LOG = os.path.join(HERE, 'r4_log.csv')
PORT = 9870


class Receiver(Node):
    def __init__(self):
        super().__init__('leader_teleop_remote')
        self.pub = self.create_publisher(JointState, '/so101/joint_command', 10)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('0.0.0.0', PORT))
        self.sock.setblocking(False)
        self.ticks = None; self.t_rx = 0.0; self.t_src = 0.0
        self.n_rx = 0; self.t_log = time.time(); self.gaps = []
        self.calib_mtime = 0; self.zero = [2048] * 6; self.sign = [1.0] * 6
        self.g_min = None; self.g_max = None
        self.load_calib()
        self.start = time.time(); self.mode_ok = False
        self.log = open(LOG, 'a', encoding='utf-8')
        if os.path.getsize(LOG) == 0:
            self.log.write('rx_time,src_time,' + ','.join(f'tick_{j}' for j in JOINTS) + ',' + ','.join(f'rad_{j}' for j in JOINTS) + '\n')
        self.create_timer(0.005, self.poll)      # UDP 수신
        self.create_timer(0.02, self.publish)    # 50 Hz 발행
        self.create_timer(1.0, self.housekeeping)
        self.get_logger().info(f'UDP {PORT} 대기 중. 2초 동안 /so101/joint_command 다른 발행자 확인 후 시작')

    def load_calib(self):
        try:
            m = os.path.getmtime(CALIB)
            if m != self.calib_mtime:
                c = json.load(open(CALIB, encoding='utf-8'))
                self.zero = [float(x) for x in c['zero_ticks']]
                self.sign = [float(x) for x in c['signs']]
                self.g_min = float(c['gripper_min']) if 'gripper_min' in c else None
                self.g_max = float(c['gripper_max']) if 'gripper_max' in c else None
                self.calib_mtime = m
                self.get_logger().info(f'보정값 적용: zero={self.zero} sign={self.sign}')
        except Exception as e:
            self.get_logger().warn(f'teleop_calib.json 읽기 실패: {e}')

    def poll(self):
        while True:
            try:
                data, _ = self.sock.recvfrom(256)
            except BlockingIOError:
                return
            except OSError:
                return
            p = data.decode(errors='ignore').split()
            if len(p) == 8 and p[0] == 'T':
                now = time.time()
                if self.t_rx:
                    self.gaps.append(now - self.t_rx)
                self.t_rx = now; self.t_src = float(p[1])
                self.ticks = [int(x) for x in p[2:]]
                self.n_rx += 1

    def rad(self):
        r = [s * (t - z) * 2.0 * math.pi / 4096.0 for t, z, s in zip(self.ticks, self.zero, self.sign)]
        if self.g_min is not None and self.g_max is not None:   # 팀 코드(leader_teleop)와 같은 그리퍼 0~1 규격
            g = (self.ticks[5] - self.g_min) / max(1.0, self.g_max - self.g_min)
            r[5] = max(0.0, min(1.0, g))
        return r

    def publish(self):
        if not self.mode_ok or self.ticks is None or time.time() - self.t_rx > 0.5:
            return
        r = self.rad()
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(JOINTS); msg.position = r
        self.pub.publish(msg)
        self.log.write(f'{self.t_rx:.4f},{self.t_src:.4f},' + ','.join(map(str, self.ticks)) + ',' + ','.join(f'{x:.4f}' for x in r) + '\n')

    def housekeeping(self):
        self.load_calib()
        n_pub = self.count_publishers('/so101/joint_command')
        if not self.mode_ok and time.time() - self.start > 2.0:
            if n_pub > 1:
                self.get_logger().error(f'/so101/joint_command 발행자가 이미 있음({n_pub - 1}개, 예: so101_waypoint). 모드 충돌 방지로 종료')
                raise SystemExit(1)
            self.mode_ok = True
            self.get_logger().info('모드 확인 OK (원격조작 단독). 조종기 신호를 기다림')
        if self.mode_ok and n_pub > 1:
            self.get_logger().error('다른 노드가 /so101/joint_command 발행을 시작함 -> 원격조작 종료')
            raise SystemExit(1)
        now = time.time()
        if now - self.t_log >= 2.0:
            rate = self.n_rx / (now - self.t_log)
            g = sorted(self.gaps) or [0]
            if self.ticks is None:
                self.get_logger().info('아직 수신 없음 (노트북 relay / 방화벽 / Tailscale 주소 확인)')
            else:
                age = (now - self.t_rx) * 1000
                self.get_logger().info(f'수신 {rate:.1f} Hz, 간격 최대 {g[-1]*1000:.0f} ms, 마지막 수신 {age:.0f} ms 전, '
                                       f'tick={self.ticks} rad={[round(x, 2) for x in self.rad()]}')
            self.n_rx = 0; self.t_log = now; self.gaps = []
            self.log.flush()


def main():
    rclpy.init()
    node = Receiver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    node.log.close()
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
