import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'logistics_pkg'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.json')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    entry_points={
        'console_scripts': [
            'duckie_driver = logistics_pkg.duckie_driver:main',
            'duckie_led_server = logistics_pkg.duckie_led_server:main',
            'line_follower = logistics_pkg.line_follower:main',
            'so101_waypoint = logistics_pkg.so101_waypoint:main',
            'mission_manager = logistics_pkg.mission_manager:main',
            'leader_teleop = logistics_pkg.leader_teleop:main',
        ],
    },
)
