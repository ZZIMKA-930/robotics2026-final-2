#!/usr/bin/env python3
"""cam_snapshot.py  (진단용) - /duckie/camera/image_raw 한 장을 저장하고,
line_follower.py 와 똑같은 방식으로 라인 검출값을 계산해서 출력한다.

실행:  pixi run python E:\\robotics_gimal\\cam_snapshot.py 이름
 -> E:\\robotics_gimal\\cam_이름.png (원본), cam_이름_mask.png (검출 결과) 저장
"""
import sys, os
import numpy as np, cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

name = sys.argv[1] if len(sys.argv) > 1 else "snap"
out_dir = os.path.dirname(os.path.abspath(__file__))

rclpy.init()
node = Node("cam_snapshot")
bridge = CvBridge()
got = {}
node.create_subscription(Image, "/duckie/camera/image_raw", lambda m: got.setdefault("img", m), 10)
for _ in range(100):
    rclpy.spin_once(node, timeout_sec=0.1)
    if "img" in got:
        break
if "img" not in got:
    print("[snap] 영상을 못 받음 - Isaac 이 Play 중인지 확인")
    sys.exit(1)

frame = bridge.imgmsg_to_cv2(got["img"], desired_encoding="bgr8")
h, w, _ = frame.shape
hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
red = cv2.bitwise_or(cv2.inRange(hsv, (0, 70, 50), (10, 255, 255)), cv2.inRange(hsv, (170, 70, 50), (179, 255, 255)))
y0 = int(h * 0.60)
gray = cv2.cvtColor(frame[y0:, :], cv2.COLOR_BGR2GRAY)
blur = cv2.GaussianBlur(gray, (5, 5), 0)
otsu, binv = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
std = float(np.std(blur))
if std < 12.0:
    binv[:] = 0
binv[red[y0:, :] > 0] = 0
m00 = cv2.moments(binv)["m00"]

print(f"[snap] 영상 {w}x{h}, ROI(아래 40%) 밝기 최소 {blur.min()} / 최대 {blur.max()} / 평균 {blur.mean():.1f}")
print(f"[snap] ROI 표준편차 std = {std:.1f}   (12.0 미만이면 '라인 없음'으로 처리됨)")
print(f"[snap] Otsu 임계값 = {otsu:.0f},  m00 = {m00:.0f}  (500 초과여야 라인 인식)")
print(f"[snap] 판정: {'라인 인식됨' if m00 > 500 else '라인 못 찾음 -> 제자리 탐색'}")

vis = frame.copy()
cv2.line(vis, (0, y0), (w, y0), (0, 255, 255), 2)
cv2.imwrite(os.path.join(out_dir, f"cam_{name}.png"), vis)
cv2.imwrite(os.path.join(out_dir, f"cam_{name}_mask.png"), binv)
print(f"[snap] 저장: cam_{name}.png, cam_{name}_mask.png")
node.destroy_node(); rclpy.shutdown()
