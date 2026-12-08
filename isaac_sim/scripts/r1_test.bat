@echo off
REM r1_test.bat - R1 auto test (LED 3 colors / cmd_vel fwd-rot-stop / each wheel)
REM Before: zenoh running, Isaac Play, launch NOT running, screen recording ON (Win+Alt+R)
cd /d E:\ros_ws\jazzy_ws

echo [R1] starting duckie_driver and duckie_led_server ...
start "r1_driver" /min cmd /c "cd /d E:\ros_ws\jazzy_ws && pixi run ros2 run logistics_pkg duckie_driver"
start "r1_led" /min cmd /c "cd /d E:\ros_ws\jazzy_ws && pixi run ros2 run logistics_pkg duckie_led_server"
timeout /t 8 /nobreak >nul

echo.
echo [R1] ===== 1. LED service: red / green / blue =====
pixi run ros2 service call /duckie_led_control duckie_interfaces/srv/SetLed "{color: 'red'}"
timeout /t 3 /nobreak >nul
pixi run ros2 service call /duckie_led_control duckie_interfaces/srv/SetLed "{color: 'green'}"
timeout /t 3 /nobreak >nul
pixi run ros2 service call /duckie_led_control duckie_interfaces/srv/SetLed "{color: 'blue'}"
timeout /t 3 /nobreak >nul

echo.
echo [R1] ===== 2. cmd_vel: forward 0.1 m/s =====
pixi run ros2 topic pub --once /duckie/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 2. cmd_vel: rotate 0.8 rad/s =====
pixi run ros2 topic pub --once /duckie/cmd_vel geometry_msgs/msg/Twist "{angular: {z: 0.8}}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 2. cmd_vel: stop =====
pixi run ros2 topic pub --once /duckie/cmd_vel geometry_msgs/msg/Twist "{}"
timeout /t 3 /nobreak >nul

echo.
echo [R1] ===== 3. wheel_cmd: LEFT wheel only =====
pixi run ros2 topic pub --once /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [4.0, 0.0]}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 3. wheel_cmd: RIGHT wheel only =====
pixi run ros2 topic pub --once /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [0.0, 4.0]}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 3. wheel_cmd: stop =====
pixi run ros2 topic pub --once /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [0.0, 0.0]}"
timeout /t 2 /nobreak >nul

echo.
echo [R1] closing driver / led server (zenoh untouched) ...
taskkill /FI "WINDOWTITLE eq r1_driver*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq r1_led*" /T /F >nul 2>&1
echo [R1] DONE. Stop screen recording (Win+Alt+R).
