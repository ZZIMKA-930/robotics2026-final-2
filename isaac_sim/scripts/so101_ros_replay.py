#!/usr/bin/env python3
"""
so101_ros_replay.py  (팀원 1 진단용)

검증된 so101_waypoints.json 시퀀스를 ROS /so101/joint_command 로 그대로 재생한다.
 - run_all(3/3 성공)과 같은 경로점, 같은 3차 보간, 같은 시간, 60 Hz 발행
 - 이게 성공하면 Isaac 쪽(ROS 경로)은 정상 -> 문제는 팀원 코드 쪽
 - 이게 실패하면 Isaac 쪽 ROS 연결(SO101_Graph) 문제

실행 (Isaac Play 중, 팀원 launch 는 끈 상태에서):
  pixi run python E:\\robotics_gimal\\so101_ros_replay.py
"""
import json
import os
import time

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

HERE = os.path.dirname(os.path.abspath(__file__))
WP_FILE = os.path.join(HERE, "so101_waypoints.json")
RATE = 60.0


def main():
    with open(WP_FILE, encoding="utf-8") as f:
        cfg = json.load(f)
    joints = cfg["joints"]
    W = cfg["waypoints"]

    rclpy.init()
    node = Node("so101_ros_replay")
    pub = node.create_publisher(JointState, "/so101/joint_command", 10)

    # 구독자(Isaac) 연결 대기
    t0 = time.time()
    while pub.get_subscription_count() == 0 and time.time() - t0 < 10:
        time.sleep(0.1)
    print(f"[replay] Isaac 구독자 수: {pub.get_subscription_count()}")

    def send(q):
        m = JointState()
        m.header.stamp = node.get_clock().now().to_msg()
        m.name = joints
        m.position = [float(v) for v in q]
        pub.publish(m)

    def move(a, b, secs):
        n = max(1, int(secs * RATE))
        for i in range(1, n + 1):
            s = i / n
            s = 3 * s * s - 2 * s * s * s
            send([x + (y - x) * s for x, y in zip(a, b)])
            time.sleep(1.0 / RATE)

    def hold(q, secs):
        for _ in range(int(secs * RATE)):
            send(q)
            time.sleep(1.0 / RATE)

    for step in cfg["sequence"]:
        print(f"[replay] {step['from']} -> {step['to']} ({step['sec']}s): {step['desc']}")
        move(W[step["from"]], W[step["to"]], step["sec"])
        hold(W[step["to"]], step["then_wait"])

    print("[replay] 끝. 큐브가 적재함 안에 있으면 Isaac 쪽 ROS 경로는 정상.")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
