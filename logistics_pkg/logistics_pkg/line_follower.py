import time
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String


class LineFollower(Node):
    def __init__(self):
        super().__init__('line_follower')
        self.declare_parameter('base_speed', 0.12)
        self.declare_parameter('slow_speed', 0.04)
        self.declare_parameter('kp', 0.0045)
        self.declare_parameter('search_omega', 0.45)
        self.declare_parameter('search_timeout_sec', 10.0)
        self.declare_parameter('stop_top_y', 360)
        self.declare_parameter('red_min_pixels', 1200)

        self.bridge = CvBridge()
        self.arrived = False
        self.failed = False
        self.search_start_time = None
        self.last_err = None

        self.sub_img = self.create_subscription(Image, '/duckie/camera/image_raw', self.cb_image, 10)
        self.pub_cmd = self.create_publisher(Twist, '/duckie/cmd_vel', 10)
        self.pub_arrived = self.create_publisher(Bool, '/mission/arrived', 10)
        self.pub_failed = self.create_publisher(String, '/mission/failed', 10)
        self.get_logger().info('LineFollower 시작 (Otsu 상대 임계값 + HSV 정지선)')

    def stop_robot(self):
        self.pub_cmd.publish(Twist())

    def cb_image(self, msg: Image):
        if self.arrived or self.failed:
            self.stop_robot()
            return

        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        h, w, _ = frame.shape

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask_r1 = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([10, 255, 255]))
        mask_r2 = cv2.inRange(hsv, np.array([170, 70, 50]), np.array([179, 255, 255]))
        red_mask = cv2.bitwise_or(mask_r1, mask_r2)

        red_ys, _ = np.where(red_mask > 0)
        red_count = len(red_ys)
        red_seen = red_count >= self.get_parameter('red_min_pixels').value

        if red_seen:
            top_y = int(np.min(red_ys))
            bottom_y = int(np.max(red_ys))
            stop_top_y = self.get_parameter('stop_top_y').value
            if bottom_y >= (h - 15) and top_y >= stop_top_y:
                self.stop_robot()
                self.arrived = True
                self.pub_arrived.publish(Bool(data=True))
                self.get_logger().info(f'정지선 도킹 완료! (top_y={top_y}, bottom_y={bottom_y}) -> /mission/arrived 1회 발행')
                return

        roi_y0 = int(h * 0.60)
        roi_bgr = frame[roi_y0:, :]
        gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)

        otsu_val, binary_inv = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        if np.std(blur) < 12.0:
            binary_inv[:] = 0
        binary_inv[red_mask[roi_y0:, :] > 0] = 0

        M = cv2.moments(binary_inv)
        cmd = Twist()

        if M['m00'] > 500:
            self.search_start_time = None
            cx = int(M['m10'] / M['m00'])
            err = cx - (w // 2)
            self.last_err = err
            kp = self.get_parameter('kp').value
            speed = self.get_parameter('slow_speed').value if red_seen else self.get_parameter('base_speed').value
            cmd.linear.x = float(speed)
            cmd.angular.z = float(-kp * err)
            self.pub_cmd.publish(cmd)
        else:
            now = time.monotonic()
            if self.search_start_time is None:
                self.search_start_time = now
            elapsed = now - self.search_start_time
            if elapsed > self.get_parameter('search_timeout_sec').value:
                self.stop_robot()
                self.failed = True
                self.pub_failed.publish(String(data='line_search_timeout'))
                self.get_logger().error('라인 탐색 10초 초과! /mission/failed 발행 후 정지')
                return
            cmd.linear.x = 0.0
            direction = -1.0 if (self.last_err is not None and self.last_err > 0) else 1.0
            cmd.angular.z = float(direction * self.get_parameter('search_omega').value)
            self.pub_cmd.publish(cmd)


def main(args=None):
    rclpy.init(args=args)
    node = LineFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.stop_robot()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
