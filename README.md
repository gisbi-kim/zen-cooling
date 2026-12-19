# Zen Cooling

ASUS Zenbook S 16 (`UX5606SA`) 리눅스/우분투 환경을 위한 GTK4 + Libadwaita 기반 CPU 팬 제어 및 실시간 전력·온도 모니터링 앱입니다.

A lightweight GTK4 + Libadwaita desktop app for CPU fan control and live thermal/power monitoring on the ASUS Zenbook S 16 (`UX5606SA`) under Linux/Ubuntu.

## 주요 기능 / Features

- **실시간 온도·팬 모니터링**: CPU 패키지 온도(`coretemp`), CPU/GPU 팬 RPM(`asus-nb-wmi`) 1초 주기 표시
  - Live CPU package temperature (`coretemp`) and CPU/GPU fan RPM (`asus-nb-wmi`) updated every second.
- **실시간 배터리·충전 전력 표시**:
  - 배터리 사용 중: 소비 전력(`W`), 전압(`V`), 전류(`A`)
  - 전원 연결(충전 중): 배터리 충전 전압(`V`), 전류(`A`), 전력(`W`) 및 `USB-PD` 연결 상태 표시
  - 충전 완료/대기/유지 및 저출력 어댑터 방전 상태 구분 표시
  - USB-C UCSI 펌웨어가 어댑터 VBUS 전압·전류를 제공하는 경우 어댑터(`V · A · W`) 정보 자동 추가 표시
- **CPU 팬 제어 모드 (`pkexec` 권한 보조 스크립트 `control.py`)**:
  - 전원 연결 시 설정 온도 이상에서 최대 속도 적용(히스테리시스: `설정 온도 - 7 °C` 이하에서 자동 복귀)
  - 전원 연결 시 항상 최대 속도(충전기 분리 시 자동 복귀)
  - 10분간 CPU 팬 최대 속도
  - ASUS 자동 제어 복귀

## 요구 사항 / Requirements

- Python 3
- PyGObject (`python3-gi`)
- GTK 4 (`gir1.2-gtk-4.0`)
- Libadwaita (`gir1.2-adw-1`)
- `pkexec` (polkit)

Ubuntu 설치 예시:

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 polkitd pkexec
```

## 설치 및 실행 / Install & Run

```bash
chmod +x install.sh
./install.sh
```

또는 바로 실행:

```bash
python3 app.py
```

설치 스크립트는 파일을 `${XDG_DATA_HOME:-$HOME/.local/share}/zen-cooling`에 배치하고 데스크톱 엔트리를 `${XDG_DATA_HOME:-$HOME/.local/share}/applications/local.zen.Cooling.desktop`에 생성합니다.

## 하드웨어 참고 사항 / Hardware Notes

- `control.py`는 안전을 위해 `/sys/class/dmi/id/board_name`이 `UX5606SA`일 때만 팬 제어를 수행합니다.
- GPU 팬은 회전수(RPM)만 표시합니다.
- UX5606SA의 현재 UCSI 펌웨어는 어댑터 VBUS 전압·전류(`ucsi-source-psy-*`)를 `0`으로 보고하므로, 충전 중 표시되는 `V · A · W`는 배터리(`BAT0`) 기준 수치입니다. `BAT0/current_now`가 없는 환경에서는 `전류(A) = 전력(W) / 전압(V)`로 계산합니다.
