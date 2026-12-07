import math
import sys
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']


class LeaderTeleop(Node):
    def __init__(self):
        super().__init__('leader_teleop')
        self.declare_parameter('mode', 'teleop')
        self.declare_parameter('port', '/dev/ttyACM0')
        self.declare_parameter('zero_ticks', [2048, 2048, 2048, 2048, 2048, 2048])
        self.declare_parameter('signs', [1.0, 1.0, 1.0, 1.0, 1.0, 1.0])

        pubs = self.get_publishers_info_by_topic('/so101/joint_command')
        if len(pubs) > 0:
            self.get_logger().error('다른 노드(waypoint)가 /so101/joint_command를 발행 중! 모드 충돌 방지로 종료합니다.')
            sys.exit(1)

        self.pub = self.create_publisher(JointState, '/so101/joint_command', 10)
        self.timer = self.create_timer(1.0 / 50.0, self.cb_tick)
        self.get_logger().info('LeaderTeleop 시작 (mode:=teleop, 50Hz)')

    def read_leader_ticks(self):
        # TODO: 실습실 연결 시 LeRobot FeetechMotorsBus로 6개 모터 raw(0~4095) 읽기 연결
        return [2048, 2048, 2048, 2048, 2048, 2048]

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
