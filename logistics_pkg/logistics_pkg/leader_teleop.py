import math
import sys
import serial
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
MOTOR_IDS = [1, 2, 3, 4, 5, 6]


class LeaderTeleop(Node):
    def __init__(self):
        super().__init__('leader_teleop')
        self.declare_parameter('mode', 'teleop')
        self.declare_parameter('port', '/dev/ttyACM0')
        self.declare_parameter('baudrate', 1000000)
        self.declare_parameter('zero_ticks', [2048, 2048, 2048, 2048, 2048, 2048])
        self.declare_parameter('signs', [1.0, 1.0, 1.0, 1.0, 1.0, 1.0])

        # 모드 분리 검사: /so101/joint_command에 다른 발행자가 있으면 즉시 종료
        pubs = self.get_publishers_info_by_topic('/so101/joint_command')
        if len(pubs) > 0:
            self.get_logger().error('다른 노드(waypoint)가 /so101/joint_command를 발행 중! 모드 충돌 방지로 종료합니다.')
            sys.exit(1)

        port = self.get_parameter('port').value
        baud = int(self.get_parameter('baudrate').value)
        try:
            self.ser = serial.Serial(port, baudrate=baud, timeout=0.01)
        except Exception as e:
            self.get_logger().error(f'Leader Arm 시리얼 포트({port}) 열기 실패: {e}')
            sys.exit(1)

        self.last_ticks = list(self.get_parameter('zero_ticks').value)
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
        if len(resp) == 8 and resp[0] == 0xFF and resp[1] == 0xFF and resp[2] == motor_id:
            return resp[5] | (resp[6] << 8)
        return None

    def read_leader_ticks(self):
        for idx, mid in enumerate(MOTOR_IDS):
            pos = self.read_sts3215_pos(mid)
            if pos is not None and 0 <= pos <= 4095:
                self.last_ticks[idx] = pos
        return list(self.last_ticks)

    def cb_tick(self):
        ticks = self.read_leader_ticks()
        zeros = self.get_parameter('zero_ticks').value
        signs = self.get_parameter('signs').value

        rad_list = [
            float(s * (t - z) * (2.0 * math.pi / 4096.0))
            for t, z, s in zip(ticks, zeros, signs)
        ]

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
