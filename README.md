<p align="center">
  <img src="fan.svg" width="96" alt="Zen Cooling">
</p>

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
  - 배터리 잔여 에너지(`Wh`), 현재 최대 충전 가능 용량(`Wh`), 출고 시 설계 용량(`Wh`) 및 배터리 수명(`%`), 충전 사이클/상한(툴팁) 표시
  - 최근 5초 평균 소비/충전 전력 기준 예상 사용 가능 시간(`x시간 yy분`) 및 완충(또는 충전 상한)까지 남은 시간 표시
- **Intel RAPL 세부 전력 분해 (1회 권한 설정 후 활성화)**:
  - `CPU 패키지 (코어 · iGPU)` / `RAM` / `화면·팬 등` 실시간 `W` 분해 표시
  - 앱 상단의 **`권한 설정`** 버튼 또는 `sudo ./setup-rapl.sh`를 1회 실행하면 `/etc/tmpfiles.d/zen-cooling-rapl.conf`에 읽기 전용(`0444`) 규칙이 등록되어 재부팅 후에도 유지됩니다.
- **배터리 절전 모드 (원클릭)**:
  - 내장 디스플레이 **60 Hz ↔ 120 Hz 즉시 전환** (`org.gnome.Mutter.DisplayConfig` D-Bus, 관리자 권한 불필요)
  - **CPU 터보 부스트 켜기/끄기** (`intel_pstate/no_turbo`, 팬 제어 중에는 추가 인증 없이 즉시 반영)
  - **배터리 전환 시 60 Hz 자동 전환 / 전원 연결 시 120 Hz 자동 복귀** 옵션 (`~/.config/zen-cooling-auto-hz`)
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

또한 로그인 시 자동 실행되도록 `${XDG_CONFIG_HOME:-$HOME/.config}/autostart/local.zen.Cooling.desktop`을 함께 등록합니다(자동 실행을 끄려면 해당 파일을 삭제하세요).

세부 전력(Intel RAPL `CPU · iGPU · RAM`)을 활성화하려면 앱의 `권한 설정` 버튼을 누르거나 아래 명령을 1회 실행하세요:

```bash
sudo "${XDG_DATA_HOME:-$HOME/.local/share}/zen-cooling/setup-rapl.sh"
```

## 하드웨어 참고 사항 / Hardware Notes

- `control.py`는 안전을 위해 `/sys/class/dmi/id/board_name`이 `UX5606SA`일 때만 팬 제어를 수행합니다.
- GPU 팬은 회전수(RPM)만 표시합니다.
- UX5606SA의 현재 UCSI 펌웨어는 어댑터 VBUS 전압·전류(`ucsi-source-psy-*`)를 `0`으로 보고하므로, 충전 중 표시되는 `V · A · W`는 배터리(`BAT0`) 기준 수치입니다. `BAT0/current_now`가 없는 환경에서는 `전류(A) = 전력(W) / 전압(V)`로 계산합니다.
