@echo off
REM r1_test.bat v2 - R1 auto test + text logs (LED 3 colors / cmd_vel fwd-rot-stop / each wheel)
REM Before: zenoh running, Isaac Play, launch NOT running, screen recording ON (Win+Alt+R)
cd /d E:\ros_ws\jazzy_ws
set LOG=E:\robotics_gimal\r1_logs
mkdir "%LOG%" 2>nul
del /q "%LOG%\*.txt" 2>nul

echo [R1] starting duckie_driver, duckie_led_server, topic loggers ...
start "r1_driver" /min cmd /c "cd /d E:\ros_ws\jazzy_ws && pixi run ros2 run logistics_pkg duckie_driver"
start "r1_led" /min cmd /c "cd /d E:\ros_ws\jazzy_ws && pixi run ros2 run logistics_pkg duckie_led_server"
start "r1_echo_led" /min cmd /c "set PYTHONUNBUFFERED=1&& cd /d E:\ros_ws\jazzy_ws && pixi run ros2 topic echo /duckie/led_state std_msgs/msg/String > %LOG%\led_state.txt"
start "r1_echo_cmd" /min cmd /c "set PYTHONUNBUFFERED=1&& cd /d E:\ros_ws\jazzy_ws && pixi run ros2 topic echo /duckie/cmd_vel geometry_msgs/msg/Twist > %LOG%\cmd_vel.txt"
start "r1_echo_wheel" /min cmd /c "set PYTHONUNBUFFERED=1&& cd /d E:\ros_ws\jazzy_ws && pixi run ros2 topic echo /duckie/wheel_cmd sensor_msgs/msg/JointState > %LOG%\wheel_cmd.txt"
timeout /t 10 /nobreak >nul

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
pixi run ros2 topic pub -t 5 -r 10 /duckie/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 2. cmd_vel: rotate 0.8 rad/s =====
pixi run ros2 topic pub -t 5 -r 10 /duckie/cmd_vel geometry_msgs/msg/Twist "{angular: {z: 0.8}}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 2. cmd_vel: stop =====
pixi run ros2 topic pub -t 5 -r 10 /duckie/cmd_vel geometry_msgs/msg/Twist "{}"
timeout /t 3 /nobreak >nul

echo.
echo [R1] ===== 3. wheel_cmd: LEFT wheel only =====
pixi run ros2 topic pub -t 5 -r 10 /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [4.0, 0.0]}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 3. wheel_cmd: RIGHT wheel only =====
pixi run ros2 topic pub -t 5 -r 10 /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [0.0, 4.0]}"
timeout /t 3 /nobreak >nul
echo [R1] ===== 3. wheel_cmd: stop =====
pixi run ros2 topic pub -t 5 -r 10 /duckie/wheel_cmd sensor_msgs/msg/JointState "{name: ['joint_wheel_left','joint_wheel_right'], velocity: [0.0, 0.0]}"
timeout /t 3 /nobreak >nul

echo.
echo [R1] closing driver / led server / loggers (zenoh untouched) ...
for %%w in (r1_driver r1_led r1_echo_led r1_echo_cmd r1_echo_wheel) do taskkill /FI "WINDOWTITLE eq %%w*" /T /F >nul 2>&1
timeout /t 2 /nobreak >nul

echo.
echo [R1] ===== log check (message counts) =====
echo led_state  :
find /c "data:" "%LOG%\led_state.txt"
echo cmd_vel    :
find /c "linear:" "%LOG%\cmd_vel.txt"
echo wheel_cmd  :
find /c "velocity:" "%LOG%\wheel_cmd.txt"
echo [R1] DONE. Stop screen recording (Win+Alt+R). Logs: %LOG%
