from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    # 주의: leader_teleop 은 모드 충돌 방지를 위해 절대 여기에 넣지 않음!
    return LaunchDescription([
        Node(package='logistics_pkg', executable='duckie_driver', name='duckie_driver', output='screen'),
        Node(package='logistics_pkg', executable='duckie_led_server', name='duckie_led_server', output='screen'),
        Node(package='logistics_pkg', executable='line_follower', name='line_follower', output='screen'),
        Node(package='logistics_pkg', executable='so101_waypoint', name='so101_waypoint',
             parameters=[{'mode': 'waypoint'}], output='screen'),
        Node(package='logistics_pkg', executable='mission_manager', name='mission_manager', output='screen'),
    ])
