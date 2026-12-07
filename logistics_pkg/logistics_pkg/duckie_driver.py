import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import JointState


class DuckieDriver(Node):
    def __init__(self):
        super().__init__('duckie_driver')
        self.declare_parameter('wheel_radius', 0.0325)  # r [m]
        self.declare_parameter('wheel_base', 0.17)      # L [m]
        self.r = self.get_parameter('wheel_radius').value
        self.L = self.get_parameter('wheel_base').value

        self.sub = self.create_subscription(Twist, '/duckie/cmd_vel', self.cb_cmd, 10)
        self.pub = self.create_publisher(JointState, '/duckie/wheel_cmd', 10)
        self.get_logger().info(f'DuckieDriver 시작 (r={self.r}m, L={self.L}m)')

    def cb_cmd(self, msg: Twist):
        v = msg.linear.x
        w = msg.angular.z

        w_left = (v - self.L * w / 2.0) / self.r
        w_right = (v + self.L * w / 2.0) / self.r

        js = JointState()
        js.header.stamp = self.get_clock().now().to_msg()
        js.name = ['joint_wheel_left', 'joint_wheel_right']
        js.velocity = [float(w_left), float(w_right)]
        self.pub.publish(js)


def main(args=None):
    rclpy.init(args=args)
    node = DuckieDriver()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
