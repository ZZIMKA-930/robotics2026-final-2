import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from duckie_interfaces.srv import SetLed

VALID_COLORS = {'red', 'green', 'blue', 'off'}


class DuckieLedServer(Node):
    def __init__(self):
        super().__init__('duckie_led_server')
        self.srv = self.create_service(SetLed, '/duckie_led_control', self.cb_led)
        self.pub = self.create_publisher(String, '/duckie/led_state', 10)
        self.get_logger().info('DuckieLedServer 준비 완료 (/duckie_led_control)')

    def cb_led(self, request, response):
        color = request.color.strip().lower()
        if color not in VALID_COLORS:
            response.success = False
            response.message = f'지원하지 않는 색: {color} (red|green|blue|off 만 가능)'
            self.get_logger().warn(response.message)
            return response

        msg = String()
        msg.data = color
        self.pub.publish(msg)

        response.success = True
        response.message = f'LED 색상을 {color}로 변경했습니다.'
        self.get_logger().info(response.message)
        return response


def main(args=None):
    rclpy.init(args=args)
    node = DuckieLedServer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
