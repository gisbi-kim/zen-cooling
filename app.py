#!/usr/bin/python3
import gi,os,subprocess,time
from pathlib import Path
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Gtk,Adw,Gdk,GLib
from control import fan_dir,plugged
base=Path(__file__).resolve().parent
def read(f,default='—'):
    try: return f.read_text().strip()
    except OSError: return default
def read_int(f):
    try: return int(read(f,''))
    except ValueError: return None
def metric(f,scale=1):
    try: return f'{int(read(f))/scale:,.0f}'
    except ValueError: return '—'
def read_usb_pd(psy_root=Path('/sys/class/power_supply')):
    mode_map={'PD_PPS':'USB-PD PPS','PD':'USB-PD','C':'USB-C'}
    for p in sorted(psy_root.glob('ucsi-source-psy-*')):
        if read(p/'online')!='1':
            continue
        raw_type=read(p/'usb_type','')
        mode=None
        for tok in raw_type.split():
            if tok.startswith('[') and tok.endswith(']'):
                key=tok[1:-1]
                mode=mode_map.get(key,key)
                break
        v_now=read_int(p/'voltage_now')
        c_now=read_int(p/'current_now')
        v_max=read_int(p/'voltage_max')
        c_max=read_int(p/'current_max')
        if v_now and v_now>0 and c_now and c_now>0:
            v=v_now/1_000_000
            a=c_now/1_000_000
            return {'mode':mode,'v':v,'a':a,'w':v*a,'is_max':False}
        if v_max and v_max>0 and c_max and c_max>0:
            v=v_max/1_000_000
            a=c_max/1_000_000
            return {'mode':mode,'v':v,'a':a,'w':v*a,'is_max':True}
        return {'mode':mode,'v':None,'a':None,'w':None,'is_max':False}
    return None
def read_battery_power(bat=Path('/sys/class/power_supply/BAT0')):
    status=read(bat/'status','')
    capacity=read(bat/'capacity','—')
    v_uv=read_int(bat/'voltage_now')
    voltage_v=(v_uv/1_000_000) if (v_uv and v_uv>0) else None
    p_uw=read_int(bat/'power_now')
    power_w=(abs(p_uw)/1_000_000) if p_uw is not None else None
    c_ua=read_int(bat/'current_now')
    current_a=(abs(c_ua)/1_000_000) if c_ua is not None else None
    if power_w is None and voltage_v is not None and current_a is not None:
        power_w=voltage_v*current_a
    if current_a is None and power_w is not None and voltage_v is not None and voltage_v>0:
        current_a=power_w/voltage_v
    return {'status':status,'capacity':capacity,'w':power_w,'v':voltage_v,'a':current_a}
def format_power_lines(is_plugged,bat_info,pd_info):
    status=bat_info.get('status','')
    capacity=bat_info.get('capacity','—')
    w=bat_info.get('w')
    v=bat_info.get('v')
    a=bat_info.get('a')
    if is_plugged:
        state_txt='충전 중' if status=='Charging' else ('충전 완료' if status=='Full' else ('배터리 방전' if status=='Discharging' else '충전 대기'))
        headline=f'전원 연결  ·  {state_txt}   {capacity}%'
    else:
        headline=f'배터리 사용 중   {capacity}%'
    has_pd_power=bool(is_plugged and pd_info and pd_info.get('v') and pd_info.get('a') and pd_info.get('w'))
    pd_tag=f'  ·  {pd_info["mode"]}' if (is_plugged and pd_info and pd_info.get('mode') and not has_pd_power) else ''
    if not is_plugged:
        if w is not None and v is not None and a is not None:
            bat_line=f'배터리 소모  {w:.1f} W  ·  {v:.2f} V  ·  {a:.2f} A'
        elif w is not None:
            bat_line=f'배터리 소모  {w:.1f} W'
        else:
            bat_line='배터리 전력 정보 없음'
    elif status=='Charging':
        if w is not None and v is not None and a is not None:
            bat_line=f'배터리 충전  {v:.2f} V  ·  {a:.2f} A  ·  {w:.1f} W{pd_tag}'
        elif w is not None:
            bat_line=f'배터리 충전  {w:.1f} W{pd_tag}'
        else:
            bat_line=f'충전 전력 정보 없음{pd_tag}'
    elif status=='Discharging':
        if w is not None and v is not None and a is not None:
            bat_line=f'배터리 방전  {w:.1f} W  ·  {v:.2f} V  ·  {a:.2f} A{pd_tag}'
        elif w is not None:
            bat_line=f'배터리 방전  {w:.1f} W{pd_tag}'
        else:
            bat_line=f'배터리 방전 중{pd_tag}'
    else:
        if w is not None and w>=0.05 and v is not None and a is not None:
            bat_line=f'충전 유지  {v:.2f} V  ·  {a:.2f} A  ·  {w:.1f} W{pd_tag}'
        elif v is not None:
            bat_line=f'충전 대기  {v:.2f} V  ·  0.00 A  ·  0.0 W{pd_tag}'
        else:
            bat_line=f'충전 대기  0.0 W{pd_tag}'
    if has_pd_power:
        prefix=f'어댑터({pd_info["mode"] or "USB-C"} 최대)' if pd_info.get('is_max') else f'어댑터({pd_info["mode"] or "USB-C"})'
        chg_line=f'{prefix}  {pd_info["v"]:.1f} V  ·  {pd_info["a"]:.2f} A  ·  {pd_info["w"]:.1f} W'
        detail=f'{chg_line}\n{bat_line}'
    else:
        detail=bat_line
    if is_plugged and not has_pd_power:
        tooltip='배터리(BAT0) 기준 실시간 충전 전압·전류·전력입니다.\n(현재 USB-C 펌웨어가 어댑터 VBUS 전압·전류를 보고하지 않습니다.)'
    elif is_plugged:
        tooltip='어댑터(USB-C PD) 및 배터리(BAT0) 기준 실시간 전력 정보입니다.'
    else:
        tooltip='배터리(BAT0) 기준 실시간 소비 전력·전압·전류입니다.'
    return headline,detail,tooltip
def label(s,style):
    return Gtk.Label(label=s,css_classes=[style],wrap=True,justify=Gtk.Justification.CENTER)
def boot(): return time.clock_gettime(time.CLOCK_BOOTTIME)
class Cool(Adw.Application):
    proc=None
    state=''
    error=''
    deadline=0
    def do_activate(self):
        if self.get_active_window():
            self.get_active_window().present()
            return
        css=Gtk.CssProvider()
        css.load_from_data(b'.hero {background:linear-gradient(120deg,#103458,#076b75);color:white;border-radius:20px;padding:15px 10px;} .power-meta {background:rgba(255,255,255,0.12);border-radius:12px;padding:6px 12px;font-size:10.5pt;font-weight:600;margin:0 6px;font-feature-settings:"tnum";} .value {font-size:22pt;font-weight:800;} .small {font-size:10pt;opacity:0.85;} .mode {padding:10px;} .ok {color:@accent_color;font-weight:bold;}')
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,600)
        w=Adw.ApplicationWindow(application=self,title='Zen Cooling',default_width=490)
        w.connect('close-request',self.close)
        box=Gtk.Box(orientation=1,spacing=9,margin_start=20,margin_end=20,margin_bottom=20)
        bar=Adw.HeaderBar(css_classes=['flat'])
        bar.set_title_widget(Adw.WindowTitle(title='Zen Cooling',subtitle='ASUS Zenbook S 16'))
        view=Adw.ToolbarView()
        view.add_top_bar(bar)
        view.set_content(box)
        w.set_content(view)
        hero=Gtk.Box(orientation=1,spacing=8,css_classes=['hero'])
        self.power=label('','heading')
        hero.append(self.power)
        self.power_detail=label('—','power-meta')
        hero.append(self.power_detail)
        row=Gtk.Box(homogeneous=True)
        self.values=[]
        for title,unit in [('CPU 온도','°C'),('CPU 팬','RPM'),('GPU 팬','RPM')]:
            col=Gtk.Box(orientation=1,spacing=4)
            v=label('—','value')
            self.values.append(v)
            for a in (label(title,'small'),v,label(unit,'small')): col.append(a)
            row.append(col)
        hero.append(row)
        box.append(hero)
        self.status=label('','ok')
        box.append(self.status)
        self.setting=Path(GLib.get_user_config_dir())/'zen-cooling-temp'
        try: self.limit=max(50,min(90,int(read(self.setting))))
        except ValueError: self.limit=75
        card=Gtk.Box(orientation=1,spacing=2,css_classes=['card','mode'])
        self.caption=label('','heading')
        card.append(self.caption)
        self.scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,50,90,1)
        self.scale.set_round_digits(0)
        self.scale.set_value(self.limit)
        self.scale.set_draw_value(False)
        self.scale.connect('value-changed',self.adjust)
        card.append(self.scale)
        self.hint=label('','small')
        card.append(self.hint)
        box.append(card)
        self.buttons={}
        self.adjust(self.scale)
        GLib.source_remove(self.pending)
        self.pending=0
        for k,title,sub in [('S','전원 연결 시 온도 기준 적용','슬라이더로 최대 속도 시작 온도 조절'),('A','전원 연결 시 항상 최대 속도','충전기를 빼면 자동 제어로 전환'),('T','10분간 CPU 팬 최대 속도','배터리 사용 중에도 CPU 팬을 최대 속도로 설정'),('R','ASUS 자동 제어','CPU 팬을 시스템에 맡기기')]:
            b=Gtk.Button(css_classes=['mode'])
            content=Gtk.Box(spacing=12)
            content.append(Gtk.Image.new_from_icon_name({'S':'preferences-system-symbolic','A':'battery-good-charging-symbolic','T':'alarm-symbolic','R':'preferences-system-symbolic'}[k]))
            col=Gtk.Box(orientation=1,spacing=3,hexpand=True)
            for s,c in ((title,'heading'),(sub,'small')):
                col.append(Gtk.Label(label=s,xalign=0,css_classes=[c],wrap=True))
            content.append(col)
            b.set_child(content)
            b.connect('clicked',self.choose,k)
            self.buttons[k]=b
            box.append(b)
        box.append(label('GPU 팬은 회전수만 표시합니다. 제어 시작 시 관리자 인증이 필요합니다.\n창을 닫아도 이번 로그인 동안 선택한 모드가 유지됩니다.','dim-label'))
        self.tick()
        GLib.timeout_add_seconds(1,self.tick)
        w.present()
    def close(self,w):
        if self.proc:
            w.hide()
            return True
        return False
    pending=0
    def adjust(self,scale):
        self.limit=round(scale.get_value())
        self.caption.set_text(f'CPU 팬 최대 속도 시작   {self.limit} °C')
        self.hint.set_text(f'50 °C   ·   {self.limit-7} °C 이하에서 자동 복귀   ·   90 °C')
        if self.pending: GLib.source_remove(self.pending)
        self.pending=GLib.timeout_add(450,self.apply_limit)
    def apply_limit(self):
        self.pending=0
        try: self.setting.write_text(str(self.limit))
        except OSError: pass
        if self.proc and self.state in ('H','C','D'):
            self.choose(None,'S')
        return False
    def choose(self,b,k):
        if not self.proc:
            self.proc=subprocess.Popen(['/usr/bin/pkexec','/usr/bin/python3','-I','-S',str(base/'control.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
            os.set_blocking(self.proc.stdout.fileno(),False)
        self.error=''
        self.state='P'
        try: self.proc.stdin.write(bytes([100+self.limit]) if k=='S' else k.encode())
        except BrokenPipeError: pass
        self.tick()
    def tick(self):
        try:
            d=fan_dir()
            core=next(p for p in Path('/sys/class/hwmon').glob('hwmon*') if read(p/'name')=='coretemp')
            for l,s in zip(self.values,[metric(core/'temp1_input',1000),metric(d/'fan1_input'),metric(d/'fan2_input')]): l.set_text(s)
            is_plugged=plugged()
            bat_info=read_battery_power()
            pd_info=read_usb_pd() if is_plugged else None
            headline,detail,tip=format_power_lines(is_plugged,bat_info,pd_info)
            self.power.set_text(headline)
            self.power_detail.set_text(detail)
            self.power_detail.set_tooltip_text(tip)
        except (OSError,StopIteration):
            self.power.set_text('센서 연결 확인 필요')
            self.power_detail.set_text('—')
        if self.proc:
            done=self.proc.poll() is not None
            for line in (self.proc.stdout.read() or b'').decode(errors='replace').splitlines():
                if line.startswith('E'): self.error='CPU 팬 제어 실패  ·  '+line[1:]
                elif line.startswith('F'): self.error='CPU 팬 자동 복귀 실패 · '+line[1:]
                elif line in ('A','B','T','R','H','C','D'):
                    if line=='T' and self.state!='T': self.deadline=boot()+600
                    self.state=line
            if done:
                self.proc.stdin.close()
                self.proc.stdout.close()
                self.proc=None
                if self.state!='R' and not self.error: self.error='인증 취소 또는 제어 중단 · 설정을 확인해 주세요'
                if self.error: self.state=''
                if self.error: self.get_active_window().present()
                elif not self.get_active_window().get_visible(): self.quit()
        left=max(0,round(self.deadline-boot()))
        self.status.set_text(self.error or {'H':'온도 기준 적용 중  ·  CPU 팬 최대 속도','C':'온도 기준 적용 중  ·  ASUS 자동 제어','D':'온도 기준 대기 중  ·  배터리 사용 중','':'실시간 모니터링  ·  앱 제어 꺼짐','P':'인증 또는 적용 대기 중…','A':'전원 연결  ·  CPU 팬 최대 속도 설정됨','B':'배터리  ·  자동 제어 중','T':f'CPU 팬 최대 속도  ·  {left//60:02}:{left%60:02} 남음','R':'ASUS 자동 제어로 복귀함'}[self.state])
        self.scale.set_sensitive(self.state!='P')
        for k,b in self.buttons.items():
            b.set_sensitive(self.state!='P')
            if k==self.state or (k=='S' and self.state in ('H','C','D')) or (k=='A' and self.state=='B'): b.add_css_class('suggested-action')
            else: b.remove_css_class('suggested-action')
        return True
if __name__=='__main__':
    Cool(application_id='local.zen.Cooling').run()
