import json
import os
import threading
import time
import rclpy
from rclpy.node import Node
from ament_index_python.packages import get_package_share_directory
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool


class SO101Waypoint(Node):
    def __init__(self):
        super().__init__('so101_waypoint')
        self.declare_parameter('mode', 'waypoint')
        self.declare_parameter('rate_hz', 60.0)

        pkg_share = get_package_share_directory('logistics_pkg')
        default_json = os.path.join(pkg_share, 'config', 'so101_waypoints.json')
        self.declare_parameter('waypoints_file', default_json)

        with open(self.get_parameter('waypoints_file').value, 'r', encoding='utf-8') as f:
            self.cfg = json.load(f)

        self.joints = self.cfg['joints']
        self.waypoints = self.cfg['waypoints']
        self.sequence = self.cfg['sequence']
        self.is_running = False
        self.is_done = False

        self.pub_cmd = self.create_publisher(JointState, '/so101/joint_command', 10)
        self.pub_loaded = self.create_publisher(Bool, '/mission/loaded', 10)
        self.sub_start = self.create_subscription(Bool, '/mission/load_start', self.cb_start, 10)

        if self.get_parameter('mode').value == 'waypoint':
            threading.Thread(target=self._init_ready, daemon=True).start()
        self.get_logger().info('SO101Waypoint 준비 완료 (mode:=waypoint, q0_ready 대기)')

    def _init_ready(self):
        t0 = time.time()
        while rclpy.ok() and self.pub_cmd.get_subscription_count() == 0 and time.time() - t0 < 10.0:
            if self.is_running: return
            time.sleep(0.1)
        dt = 1.0 / float(self.get_parameter("rate_hz").value)
        for _ in range(int(2.0 / dt)):
            if not rclpy.ok() or self.is_running: return
            self.publish_joints(self.waypoints["q0_ready"])
            time.sleep(dt)

    def publish_joints(self, positions):
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(self.joints)
        msg.position = [float(p) for p in positions]
        self.pub_cmd.publish(msg)

    def cb_start(self, msg: Bool):
        if not msg.data:
            return
        if self.get_parameter('mode').value != 'waypoint':
            self.get_logger().warn('현재 모드가 waypoint가 아니므로 무시함')
            return
        if self.is_running or self.is_done:
            self.get_logger().warn('[ignored] 이미 적재 실행 중 -> 중복 /mission/load_start 무시')
            return

        self.is_running = True
        threading.Thread(target=self.run_sequence, daemon=True).start()

    def run_sequence(self):
        hz = float(self.get_parameter('rate_hz').value)
        dt = 1.0 / hz
        self.get_logger().info('SO-101 9단계 경로점 적재 시작!')
        try:
            for idx, step in enumerate(self.sequence):
                q_from = self.waypoints[step['from']]
                q_to = self.waypoints[step['to']]
                sec = float(step['sec'])
                then_wait = float(step.get('then_wait', 0.0))

                steps = max(1, int(sec * hz))
                for i in range(1, steps + 1):
                    t = i / steps
                    s = 3.0 * (t ** 2) - 2.0 * (t ** 3)
                    q_now = [a + (b - a) * s for a, b in zip(q_from, q_to)]
                    self.publish_joints(q_now)
                    time.sleep(dt)

                for _ in range(int(then_wait * hz)):
                    self.publish_joints(q_to)
                    time.sleep(dt)

            self.is_done = True
            self.pub_loaded.publish(Bool(data=True))
            self.get_logger().info('SO-101 적재 완료 -> /mission/loaded 발행!')
        finally:
            self.is_running = False


def main(args=None):
    rclpy.init(args=args)
    node = SO101Waypoint()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
