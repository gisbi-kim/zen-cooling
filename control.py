from pathlib import Path
import os,select,signal,sys,time

TURBO_PATH=Path('/sys/devices/system/cpu/intel_pstate/no_turbo')

def fan_dir():
    return next(d for d in Path('/sys/devices/platform/asus-nb-wmi/hwmon').glob('hwmon*') if (d/'name').read_text().strip()=='asus')

def plugged():
    return Path('/sys/class/power_supply/AC0/online').read_text().strip()=='1'

def set_mode(d,fast):
    f=d/'pwm1_enable'
    value='0' if fast else '2'
    f.write_text(value+'\n')
    if f.read_text().strip()!=value:
        raise OSError('CPU 팬 모드 확인 실패')

def set_turbo(enabled):
    value='0' if enabled else '1'
    TURBO_PATH.write_text(value+'\n')
    if TURBO_PATH.read_text().strip()!=value:
        raise OSError('CPU 터보 설정 확인 실패')

def stop(*args):
    raise SystemExit()

def temperature():
    for d in Path('/sys/class/hwmon').glob('hwmon*'):
        if (d/'name').read_text().strip()=='coretemp':
            return int((d/'temp1_input').read_text()) / 1000
    raise OSError('CPU 온도 센서 없음')

def run():
    if Path('/sys/class/dmi/id/board_name').read_text().strip()!='UX5606SA': return
    d=fan_dir()
    if (d/'pwm1').exists(): return
    for sig in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT):
        signal.signal(sig,stop)
    mode=None
    active=None
    reported=None
    limit=75
    last=0
    deadline=0
    try:
        while True:
            if select.select([0],[],[],1)[0]:
                cmd=os.read(0,1)
                if cmd in (b'N',b'U'):
                    try:
                        set_turbo(cmd==b'U')
                        os.write(1,b'TN\n' if cmd==b'N' else b'TU\n')
                    except (OSError,ValueError) as e:
                        try: os.write(1,('E'+str(e)+'\n').encode())
                        except OSError: pass
                    continue
                if cmd and 150<=cmd[0]<=190:
                    limit=cmd[0]-100
                    mode=b'S'
                elif cmd in (b'A',b'T',b'R'): mode=cmd
                else: break
                reported=None
                deadline=time.clock_gettime(time.CLOCK_BOOTTIME)+600
            now=time.clock_gettime(time.CLOCK_BOOTTIME)
            if not mode: continue
            if mode==b'R' or (mode==b'T' and now>=deadline): break
            fast=mode==b'T' or plugged()
            status=mode if fast else b'B'
            if mode==b'S':
                status=b'D'
                if fast:
                    temp=temperature()
                    fast=temp>=limit or (bool(active) and temp>limit-7)
                    status=b'H' if fast else b'C'
            if fast!=active or now-last>5:
                set_mode(d,fast)
                active=fast
            if status!=reported:
                os.write(1,status+b'\n')
                reported=status
            last=now
    except (OSError,ValueError) as e:
        try: os.write(1,('E'+str(e)+'\n').encode())
        except OSError: pass
    finally:
        for attempt in range(3):
            try:
                set_mode(d,False)
                break
            except OSError as e:
                if attempt==2:
                    os.write(1,('F'+str(e)+'\n').encode())
                    raise
                time.sleep(.4)
        os.write(1,b'R\n')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--turbo' and sys.argv[2] in ('on','off'):
        try:
            set_turbo(sys.argv[2]=='on')
        except (OSError,ValueError) as e:
            sys.stderr.write(str(e)+'\n')
            sys.exit(1)
    else:
        run()
