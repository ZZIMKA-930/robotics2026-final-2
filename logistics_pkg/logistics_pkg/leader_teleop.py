import math
import sys
import serial
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
MOTOR_IDS = [1, 2, 3, 4, 5, 6]
DEFAULT_LEADER_PORT = '/dev/serial/by-id/usb-1a86_USB_Single_Serial_5AB9069086-if00'


class LeaderTeleop(Node):
    def __init__(self):
        super().__init__('leader_teleop')
        self.declare_parameter('mode', 'teleop')
        self.declare_parameter('port', DEFAULT_LEADER_PORT)
        self.declare_parameter('baudrate', 1000000)
        # leader_g2.json 보정값의 관절별 (range_min + range_max) / 2
        self.declare_parameter('zero_ticks', [2054.5, 2024.5, 1982.5, 2018.5, 2047.5, 2054.0])
        self.declare_parameter('signs', [1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
        # leader_g2.json 그리퍼 range_min / range_max (so101_waypoints.json의 0.0~1.0 규격 매핑용)
        self.declare_parameter('gripper_min', 1466.0)
        self.declare_parameter('gripper_max', 2642.0)

        # 모드 분리 검사: /so101/joint_command에 다른 발행자가 있으면 즉시 종료
        pubs = self.get_publishers_info_by_topic('/so101/joint_command')
        if len(pubs) > 0:
            self.get_logger().error('다른 노드(waypoint)가 /so101/joint_command를 발행 중! 모드 충돌 방지로 종료합니다.')
            sys.exit(1)

        port = self.get_parameter('port').value
        baud = int(self.get_parameter('baudrate').value)
        try:
            self.ser = serial.Serial(port, baudrate=baud, timeout=0.003)
        except Exception as e:
            self.get_logger().error(f'Leader Arm 시리얼 포트({port}) 열기 실패: {e}')
            sys.exit(1)

        self.last_ticks = [float(z) for z in self.get_parameter('zero_ticks').value]
        self.pub = self.create_publisher(JointState, '/so101/joint_command', 10)
        self.timer = self.create_timer(1.0 / 50.0, self.cb_tick)  # 50Hz
        self.get_logger().info(f'LeaderTeleop 시작 (mode:=teleop, port={port}, 50Hz)')

    def read_sts3215_pos(self, motor_id: int):
        # Feetech STS3215 Present_Position (주소 0x38, 2바이트) 읽기 패킷
        checksum = (~(motor_id + 0x04 + 0x02 + 0x38 + 0x02)) & 0xFF
        packet = bytes([0xFF, 0xFF, motor_id, 0x04, 0x02, 0x38, 0x02, checksum])
        self.ser.reset_input_buffer()
        self.ser.write(packet)
        resp = self.ser.read(8)
        if len(resp) == 8 and resp[0] == 0xFF and resp[1] == 0xFF and resp[2] == motor_id and resp[3] == 0x04:
            resp_cs = (~(resp[2] + resp[3] + resp[4] + resp[5] + resp[6])) & 0xFF
            if resp[7] == resp_cs:
                return resp[5] | (resp[6] << 8)
        return None

    def read_leader_ticks(self):
        for idx, mid in enumerate(MOTOR_IDS):
            pos = self.read_sts3215_pos(mid)
            if pos is not None and 0 <= pos <= 4095:
                self.last_ticks[idx] = float(pos)
        return list(self.last_ticks)

    def cb_tick(self):
        ticks = self.read_leader_ticks()
        zeros = self.get_parameter('zero_ticks').value
        signs = self.get_parameter('signs').value

        # 1~5번 관절: 중앙값 기준 라디안 변환
        rad_list = [
            float(s * (t - z) * (2.0 * math.pi / 4096.0))
            for t, z, s in zip(ticks[:5], zeros[:5], signs[:5])
        ]

        # 6번 관절(gripper): so101_waypoints.json 규격(0.0=closed ~ 1.0=open)에 맞춰 정규화
        g_min = float(self.get_parameter('gripper_min').value)
        g_max = float(self.get_parameter('gripper_max').value)
        g_norm = (ticks[5] - g_min) / max(1.0, (g_max - g_min))
        g_norm = max(0.0, min(1.0, g_norm))
        if float(signs[5]) < 0.0:
            g_norm = 1.0 - g_norm
        rad_list.append(float(g_norm))

        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(JOINTS)
        msg.position = rad_list
        self.pub.publish(msg)

    def destroy_node(self):
        if hasattr(self, 'ser') and self.ser.is_open:
            self.ser.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = LeaderTeleop()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
