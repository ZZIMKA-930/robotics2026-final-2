"""laptop_relay.py  -  노트북에서 실행 (Python 표준 라이브러리만 사용, 설치 필요 없음)
젯슨이 출력하는 줄을 표준입력으로 받아 집 PC(Tailscale 주소)로 UDP 전송한다.

사용 (cmd 창):
  ssh lerobot@192.168.50.12 "docker exec lerobot python3 -u /root/leader_read.py --port /dev/ttyACM0" | python laptop_relay.py --host 100.x.y.z
가짜 신호 시험 (젯슨 없이):
  python laptop_relay.py --fake --host 127.0.0.1
"""
import argparse, math, socket, sys, time

ap = argparse.ArgumentParser()
ap.add_argument('--host', required=True)
ap.add_argument('--port', type=int, default=9870)
ap.add_argument('--fake', action='store_true', help='젯슨 없이 사인파 가짜 신호')
a = ap.parse_args()

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
dst = (a.host, a.port)
n = 0; t_log = time.time()

def send(line):
    global n, t_log
    sock.sendto(line.encode(), dst)
    n += 1
    now = time.time()
    if now - t_log >= 2.0:
        print(f'[relay] {n / (now - t_log):.1f} Hz 전송 중 -> {dst[0]}:{dst[1]}  마지막: {line.strip()}', file=sys.stderr, flush=True)
        n = 0; t_log = now

if a.fake:
    print('[relay] 가짜 신호: 관절 6개를 번갈아 ±20도 흔듦 (Ctrl+C 종료)', file=sys.stderr)
    t0 = time.time()
    while True:
        t = time.time() - t0
        k = int(t // 4) % 6                      # 4초마다 다음 관절
        ticks = [2048] * 6
        ticks[k] = int((2054 if k == 5 else 2048) + 228 * math.sin(2 * math.pi * t / 4.0))   # 228 tick = 20도
        send('T %.4f %d %d %d %d %d %d\n' % (time.time(), *ticks))
        time.sleep(0.02)
else:
    for line in sys.stdin:
        if line.startswith('T '):
            send(line)
        elif line.strip():
            print(line.rstrip(), file=sys.stderr, flush=True)   # 젯슨 쪽 에러 메시지 그대로 보여 줌
