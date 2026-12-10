#!/usr/bin/env python3
"""leader_read.py  -  젯슨(lerobot 컨테이너 안)에서 실행
조종기(리더암) STS3215 모터 6개 위치를 읽어서 한 줄씩 출력한다.
  출력 형식:  T <unix_time> p1 p2 p3 p4 p5 p6      (p = 0~4095)

사용:
  python3 -u leader_read.py --scan                  # 어느 포트가 조종기인지 찾기 (조종기를 흔들면서)
  python3 -u leader_read.py --port /dev/ttyACM0     # 50 Hz 로 계속 출력
모터 읽기 패킷은 팀 코드 logistics_pkg/leader_teleop.py 와 같다.
"""
import argparse, glob, sys, time
import serial

IDS = [1, 2, 3, 4, 5, 6]

def read_pos(ser, mid):
    chk = (~(mid + 0x04 + 0x02 + 0x38 + 0x02)) & 0xFF
    ser.reset_input_buffer()
    ser.write(bytes([0xFF, 0xFF, mid, 0x04, 0x02, 0x38, 0x02, chk]))
    r = ser.read(8)
    if len(r) == 8 and r[0] == 0xFF and r[1] == 0xFF and r[2] == mid:
        v = r[5] | (r[6] << 8)
        if 0 <= v <= 4095:
            return v
    return None

def read_all(ser, last):
    for i, mid in enumerate(IDS):
        v = read_pos(ser, mid)
        if v is not None:
            last[i] = v
    return last

def scan(baud):
    ports = sorted(glob.glob('/dev/ttyACM*') + glob.glob('/dev/ttyUSB*'))
    if not ports:
        print('[scan] 포트 없음 (/dev/ttyACM*). 컨테이너에 장치가 연결돼 있는지 확인'); return
    print('[scan] 4초 동안 조종기를 계속 흔들어 줘 ...', flush=True)
    for p in ports:
        try:
            ser = serial.Serial(p, baudrate=baud, timeout=0.01)
        except Exception as e:
            print(f'[scan] {p}: 열기 실패 ({e})'); continue
        last = [None] * 6; mins = [9999] * 6; maxs = [-1] * 6; ok = 0
        t0 = time.time()
        while time.time() - t0 < 4.0:
            read_all(ser, last)
            for i, v in enumerate(last):
                if v is not None:
                    ok += 1; mins[i] = min(mins[i], v); maxs[i] = max(maxs[i], v)
            time.sleep(0.02)
        ser.close()
        span = [(maxs[i] - mins[i]) if maxs[i] >= 0 else None for i in range(6)]
        moved = sum(1 for s in span if s and s > 30)
        print(f'[scan] {p}: 응답 {ok}회, 현재값 {last}, 움직인 폭 {span}  -> {"조종기로 보임" if moved >= 2 else "안 움직임"}', flush=True)

def stream(port, baud, hz):
    ser = serial.Serial(port, baudrate=baud, timeout=0.01)
    last = [2048] * 6
    dt = 1.0 / hz
    while True:
        t = time.time()
        read_all(ser, last)
        sys.stdout.write('T %.4f %d %d %d %d %d %d\n' % (t, *last))
        sys.stdout.flush()
        rest = dt - (time.time() - t)
        if rest > 0:
            time.sleep(rest)

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', default='/dev/ttyACM0')
    ap.add_argument('--baud', type=int, default=1000000)
    ap.add_argument('--hz', type=float, default=50.0)
    ap.add_argument('--scan', action='store_true')
    a = ap.parse_args()
    if a.scan:
        scan(a.baud)
    else:
        try:
            stream(a.port, a.baud, a.hz)
        except KeyboardInterrupt:
            pass
