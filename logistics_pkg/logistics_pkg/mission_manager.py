import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
from duckie_interfaces.srv import SetLed


class MissionManager(Node):
    def __init__(self):
        super().__init__('mission_manager')
        self.declare_parameter('load_timeout_sec', 60.0)

        self.state = 'FOLLOW'
        self.loading_start_time = None
        self.initial_led_sent = False

        self.cli_led = self.create_client(SetLed, '/duckie_led_control')
        self.pub_load_start = self.create_publisher(Bool, '/mission/load_start', 10)

        self.sub_arrived = self.create_subscription(Bool, '/mission/arrived', self.cb_arrived, 10)
        self.sub_loaded = self.create_subscription(Bool, '/mission/loaded', self.cb_loaded, 10)
        self.sub_failed = self.create_subscription(String, '/mission/failed', self.cb_failed, 10)

        self.timer = self.create_timer(0.5, self.on_timer)

        if self.call_led('red', wait_sec=1.0):
            self.initial_led_sent = True
        self.get_logger().info('MissionManager 시작! 초기 상태: FOLLOW (LED red)')

    def call_led(self, color: str, wait_sec: float = 1.0) -> bool:
        if not self.cli_led.wait_for_service(timeout_sec=wait_sec):
            self.get_logger().warn(f'LED 서비스 대기 실패 ({color})')
            return False
        req = SetLed.Request()
        req.color = color
        self.cli_led.call_async(req)
        self.get_logger().info(f'LED 서비스 호출 -> {color}')
        return True

    def cb_arrived(self, msg: Bool):
        if not msg.data:
            return
        if self.state != 'FOLLOW':
            self.get_logger().warn(f'[ignored] 현재 상태({self.state})에서 /mission/arrived 무시')
            return

        self.initial_led_sent = True
        self.state = 'ARRIVED'
        self.get_logger().info('상태 전이: FOLLOW -> ARRIVED')
        self.call_led('green')

        self.state = 'LOADING'
        self.loading_start_time = time.monotonic()
        self.pub_load_start.publish(Bool(data=True))
        self.get_logger().info('상태 전이: ARRIVED -> LOADING (/mission/load_start 발행)')

    def cb_loaded(self, msg: Bool):
        if not msg.data:
            return
        if self.state != 'LOADING':
            self.get_logger().warn(f'[ignored] 현재 상태({self.state})에서 /mission/loaded 무시')
            return

        self.state = 'DONE'
        self.loading_start_time = None
        self.call_led('blue')
        self.get_logger().info('상태 전이: LOADING -> DONE (LED blue)')

    def cb_failed(self, msg: String):
        if self.state in ('DONE', 'STOP'):
            return
        self.initial_led_sent = True
        self.state = 'STOP'
        self.loading_start_time = None
        self.call_led('red')
        self.get_logger().error(f'실패 신호 수신({msg.data}) -> STOP (LED red)')

    def on_timer(self):
        # 런치 직후 LED 서버 기동이 늦은 경우 초기 red LED 호출을 자동 재시도
        if not self.initial_led_sent and self.state == 'FOLLOW':
            if self.cli_led.service_is_ready():
                if self.call_led('red', wait_sec=0.0):
                    self.initial_led_sent = True

        if self.state == 'LOADING' and self.loading_start_time is not None:
            elapsed = time.monotonic() - self.loading_start_time
            if elapsed > float(self.get_parameter('load_timeout_sec').value):
                self.state = 'STOP'
                self.loading_start_time = None
                self.call_led('red')
                self.get_logger().error('적재 60초 초과(I-04) -> STOP (LED red)')


def main(args=None):
    rclpy.init(args=args)
    node = MissionManager()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
