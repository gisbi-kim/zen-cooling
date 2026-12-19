#!/usr/bin/python3
import gi,os,subprocess,time
from pathlib import Path
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Gtk,Adw,Gdk,Gio,GLib
from control import fan_dir,plugged
base=Path(__file__).resolve().parent
TURBO_PATH=Path('/sys/devices/system/cpu/intel_pstate/no_turbo')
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
    e_now_uwh=read_int(bat/'energy_now')
    e_full_uwh=read_int(bat/'energy_full')
    e_design_uwh=read_int(bat/'energy_full_design')
    ref_v_uv=v_uv if (v_uv and v_uv>0) else read_int(bat/'voltage_min_design')
    def _to_wh(e_val,charge_name):
        if e_val is not None and e_val>=0:
            return e_val/1_000_000
        if ref_v_uv and ref_v_uv>0:
            c_val=read_int(bat/charge_name)
            if c_val is not None and c_val>=0:
                return (c_val*ref_v_uv)/1_000_000_000_000
        return None
    energy_now=_to_wh(e_now_uwh,'charge_now')
    energy_full=_to_wh(e_full_uwh,'charge_full')
    energy_design=_to_wh(e_design_uwh,'charge_full_design')
    health=(energy_full/energy_design*100.0) if (energy_full is not None and energy_design is not None and energy_design>0) else None
    c_raw=read_int(bat/'cycle_count')
    cycles=c_raw if (c_raw is not None and c_raw>=0) else None
    lim_raw=read_int(bat/'charge_control_end_threshold')
    charge_limit=lim_raw if (lim_raw is not None and 50<=lim_raw<=100) else None
    return {'status':status,'capacity':capacity,'w':power_w,'v':voltage_v,'a':current_a,'energy_now':energy_now,'energy_full':energy_full,'energy_design':energy_design,'health':health,'cycles':cycles,'charge_limit':charge_limit}
def format_duration(hours):
    mins=round(hours*60)
    if mins<1: return '1분 미만'
    if mins>=60: return f'{mins//60}시간 {mins%60:02d}분'
    return f'{mins}분'
def format_battery_health(is_plugged,bat_info,avg_w=None):
    status=bat_info.get('status','')
    e_now=bat_info.get('energy_now')
    e_full=bat_info.get('energy_full')
    e_design=bat_info.get('energy_design')
    health=bat_info.get('health')
    cycles=bat_info.get('cycles')
    charge_limit=bat_info.get('charge_limit')
    if e_now is not None and e_full is not None and e_design is not None and health is not None:
        cap_line=f'잔여 {e_now:.1f} Wh  /  최대 {e_full:.1f} Wh  (설계 {e_design:.1f} Wh · 수명 {health:.1f}%)'
    elif e_now is not None and e_full is not None:
        cap_line=f'잔여 {e_now:.1f} Wh  /  최대 {e_full:.1f} Wh'
    elif e_now is not None:
        cap_line=f'잔여 {e_now:.1f} Wh'
    else:
        cap_line=None
    tip_lines=['출고 시 설계 용량 대비 현재 완전 충전 가능 용량과 잔여 에너지입니다.']
    if cycles is not None:
        tip_lines.append(f'충전 사이클: {cycles}회')
    if charge_limit is not None:
        tip_lines.append(f'충전 상한: {charge_limit}%')
    cap_tooltip='\n'.join(tip_lines)
    rate_w=avg_w if (avg_w is not None and avg_w>0) else bat_info.get('w')
    eta_line=None
    if not is_plugged or status=='Discharging':
        if e_now is not None and rate_w is not None and rate_w>=0.3:
            hrs=e_now/rate_w
            if hrs<=99.0:
                eta_line=f'현재 속도로 약 {format_duration(hrs)} 사용 가능'
        elif e_now is not None:
            eta_line='사용 가능 시간 계산 중…'
    elif status=='Charging':
        if e_now is not None and e_full is not None and rate_w is not None and rate_w>=0.5:
            target_pct=charge_limit if charge_limit else 100
            target_wh=e_full*(target_pct/100.0)
            if target_wh>e_now:
                hrs=(target_wh-e_now)/rate_w
                if hrs<=99.0:
                    target_lbl='완충' if target_pct==100 else f'{target_pct}% 충전'
                    eta_line=f'현재 속도로 {target_lbl}까지 약 {format_duration(hrs)}'
            else:
                eta_line='목표 충전량 도달'
    return cap_line,eta_line,cap_tooltip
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
class RaplMonitor:
    def __init__(self,root=Path('/sys/class/powercap')):
        self.root=root
        self.domains={}
        self.prev=None
        self.prev_time=None
        pkg=root/'intel-rapl:0'
        if (pkg/'energy_uj').exists():
            self.domains['package']=pkg
            for sub in sorted(pkg.glob('intel-rapl:0:*')):
                if not sub.is_dir() or not (sub/'energy_uj').exists():
                    continue
                name=read(sub/'name','').lower()
                if name in ('core','uncore','dram'):
                    self.domains[name]=sub
    def status(self):
        pkg=self.domains.get('package')
        if not pkg or not (pkg/'energy_uj').exists():
            return 'missing'
        if not os.access(pkg/'energy_uj',os.R_OK):
            return 'permission'
        return 'ok'
    def sample(self):
        st=self.status()
        if st!='ok':
            self.prev=None
            self.prev_time=None
            return {'status':st}
        now=time.monotonic()
        cur={}
        ranges={}
        for k,d in self.domains.items():
            val=read_int(d/'energy_uj')
            if val is not None:
                cur[k]=val
                mx=read_int(d/'max_energy_range_uj')
                ranges[k]=mx if (mx and mx>0) else None
        if self.prev is None or self.prev_time is None:
            self.prev=cur
            self.prev_time=now
            return {'status':'ok','ready':False}
        dt=now-self.prev_time
        if dt<0.2:
            return {'status':'ok','ready':False}
        watts={}
        for k,val in cur.items():
            old=self.prev.get(k)
            if old is None:
                continue
            delta=val-old
            if delta<0:
                mx=ranges.get(k)
                if mx is not None:
                    delta+=mx
                else:
                    continue
            w=delta/(dt*1_000_000)
            if w>=0:
                watts[k]=w
        self.prev=cur
        self.prev_time=now
        return {'status':'ok','ready':bool(watts),**watts}
def format_rapl_line(rapl_data,is_plugged,bat_w):
    st=rapl_data.get('status') if rapl_data else 'missing'
    if st=='missing':
        return None,False
    if st=='permission':
        return '세부 전력(CPU · iGPU · RAM) 표시: 1회 권한 설정 필요',True
    if not rapl_data.get('ready'):
        return '세부 전력 측정 중…',False
    pkg=rapl_data.get('package')
    core=rapl_data.get('core')
    uncore=rapl_data.get('uncore')
    dram=rapl_data.get('dram')
    parts=[]
    if pkg is not None:
        sub=[]
        if core is not None: sub.append(f'코어 {core:.1f}')
        if uncore is not None: sub.append(f'iGPU {uncore:.1f}')
        if sub:
            parts.append(f'CPU {pkg:.1f} W ({" · ".join(sub)})')
        else:
            parts.append(f'CPU {pkg:.1f} W')
    if dram is not None:
        parts.append(f'RAM {dram:.1f} W')
    if not is_plugged and bat_w is not None and pkg is not None:
        other=max(0.0,bat_w-pkg-(dram or 0.0))
        parts.append(f'화면·팬 등 {other:.1f} W')
    return ('  ·  '.join(parts) if parts else '세부 전력 측정 중…'),False
def read_turbo_disabled():
    val=read(TURBO_PATH,'')
    if val=='1': return True
    if val=='0': return False
    return None
def _mutter_get_state():
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    res=bus.call_sync('org.gnome.Mutter.DisplayConfig','/org/gnome/Mutter/DisplayConfig','org.gnome.Mutter.DisplayConfig','GetCurrentState',None,None,Gio.DBusCallFlags.NONE,-1,None)
    return bus,res.unpack()
def get_builtin_display_info():
    try:
        _,(_,monitors,_,_)=_mutter_get_state()
        for spec,modes,mprops in monitors:
            conn=spec[0]
            if not (mprops.get('is-builtin') or conn.startswith('eDP')):
                continue
            cur=next((m for m in modes if m[6].get('is-current')),None)
            if not cur:
                continue
            _,cw,ch,chz,_,_,cprops=cur
            cur_vrr=cprops.get('refresh-rate-mode')=='variable'
            cands=[m for m in modes if m[1]==cw and m[2]==ch and (m[6].get('refresh-rate-mode')=='variable')==cur_vrr]
            if not cands:
                continue
            min_hz=min(m[3] for m in cands)
            max_hz=max(m[3] for m in cands)
            return {'connector':conn,'hz':round(chz),'low_hz':round(min_hz),'high_hz':round(max_hz),'can_switch':(max_hz-min_hz)>=20}
    except Exception:
        pass
    return None
def set_builtin_hz(low,method=1):
    try:
        bus,(serial,monitors,logical_monitors,props)=_mutter_get_state()
        conn_modes={}
        changed=False
        found_builtin=False
        for spec,modes,mprops in monitors:
            conn=spec[0]
            cur=next((m for m in modes if m[6].get('is-current')),None)
            if not cur:
                continue
            cur_id,cw,ch,_,_,_,cprops=cur
            target_id=cur_id
            if mprops.get('is-builtin') or conn.startswith('eDP'):
                found_builtin=True
                cur_vrr=cprops.get('refresh-rate-mode')=='variable'
                cands=[m for m in modes if m[1]==cw and m[2]==ch and (m[6].get('refresh-rate-mode')=='variable')==cur_vrr]
                if cands:
                    target=min(cands,key=lambda m:abs(m[3]-60.0)) if low else max(cands,key=lambda m:m[3])
                    target_id=target[0]
                    if target_id!=cur_id:
                        changed=True
            conn_modes[conn]=(target_id,mprops)
        if not found_builtin:
            return False
        if not changed and method!=0:
            return True
        lm_tuples=[]
        for x,y,scale,transform,primary,lm_mons,_ in logical_monitors:
            mon_tuples=[]
            for spec in lm_mons:
                conn=spec[0]
                if conn not in conn_modes:
                    continue
                mode_id,mprops=conn_modes[conn]
                opts={}
                if 'color-mode' in mprops:
                    opts['color-mode']=GLib.Variant('u',mprops['color-mode'])
                if 'rgb-range' in mprops:
                    opts['rgb-range']=GLib.Variant('u',mprops['rgb-range'])
                mon_tuples.append((conn,mode_id,opts))
            if mon_tuples:
                lm_tuples.append((x,y,scale,transform,primary,mon_tuples))
        apply_props={}
        if props.get('supports-changing-layout-mode') and 'layout-mode' in props:
            apply_props['layout-mode']=GLib.Variant('u',props['layout-mode'])
        params=GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})',(serial,method,lm_tuples,apply_props))
        bus.call_sync('org.gnome.Mutter.DisplayConfig','/org/gnome/Mutter/DisplayConfig','org.gnome.Mutter.DisplayConfig','ApplyMonitorsConfig',params,None,Gio.DBusCallFlags.NONE,-1,None)
        return True
    except Exception:
        return False
def label(s,style):
    return Gtk.Label(label=s,css_classes=[style],wrap=True,justify=Gtk.Justification.CENTER)
def boot(): return time.clock_gettime(time.CLOCK_BOOTTIME)
class Cool(Adw.Application):
    proc=None
    helper_proc=None
    rapl_proc=None
    state=''
    error=''
    deadline=0
    last_plugged=None
    tick_count=0
    disp_info=None
    power_hist=None
    power_hist_key=None
    def do_activate(self):
        if self.get_active_window():
            self.get_active_window().present()
            return
        self.rapl=RaplMonitor()
        self.power_hist=[]
        self.power_hist_key=None
        css=Gtk.CssProvider()
        css.load_from_data(b'.hero {background:linear-gradient(120deg,#103458,#076b75);color:white;border-radius:20px;padding:15px 10px;} .power-meta {background:rgba(255,255,255,0.12);border-radius:12px;padding:6px 12px;font-size:10.5pt;font-weight:600;margin:0 6px;font-feature-settings:"tnum";} .bat-meta {font-size:9.5pt;opacity:0.92;font-feature-settings:"tnum";} .bat-eta {font-size:10pt;font-weight:700;color:#9ef5ea;font-feature-settings:"tnum";} .rapl-line {font-size:9.5pt;opacity:0.9;font-feature-settings:"tnum";} .rapl-btn {padding:2px 10px;min-height:24px;font-size:9pt;} .value {font-size:22pt;font-weight:800;} .small {font-size:10pt;opacity:0.85;} .mode {padding:10px;} .ok {color:@accent_color;font-weight:bold;}')
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,600)
        w=Adw.ApplicationWindow(application=self,title='Zen Cooling',default_width=520)
        w.connect('close-request',self.close)
        box=Gtk.Box(orientation=1,spacing=9,margin_start=20,margin_end=20,margin_bottom=20)
        bar=Adw.HeaderBar(css_classes=['flat'])
        bar.set_title_widget(Adw.WindowTitle(title='Zen Cooling',subtitle='ASUS Zenbook S 16'))
        scroller=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,propagate_natural_height=True,max_content_height=900)
        scroller.set_child(box)
        view=Adw.ToolbarView()
        view.add_top_bar(bar)
        view.set_content(scroller)
        w.set_content(view)
        hero=Gtk.Box(orientation=1,spacing=8,css_classes=['hero'])
        self.power=label('','heading')
        hero.append(self.power)
        self.power_detail=label('—','power-meta')
        hero.append(self.power_detail)
        self.bat_box=Gtk.Box(orientation=1,spacing=2)
        self.bat_cap=label('','bat-meta')
        self.bat_eta=label('','bat-eta')
        self.bat_box.append(self.bat_cap)
        self.bat_box.append(self.bat_eta)
        self.bat_box.set_visible(False)
        hero.append(self.bat_box)
        self.rapl_row=Gtk.Box(spacing=8,halign=Gtk.Align.CENTER)
        self.rapl_label=label('','rapl-line')
        self.rapl_btn=Gtk.Button(label='권한 설정',css_classes=['rapl-btn'])
        self.rapl_btn.connect('clicked',self.enable_rapl)
        self.rapl_btn.set_visible(False)
        self.rapl_row.append(self.rapl_label)
        self.rapl_row.append(self.rapl_btn)
        hero.append(self.rapl_row)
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
        self.auto_hz_setting=Path(GLib.get_user_config_dir())/'zen-cooling-auto-hz'
        eco=Gtk.Box(orientation=1,spacing=8,css_classes=['card','mode'])
        eco_top=Gtk.Box(spacing=10)
        eco_titles=Gtk.Box(orientation=1,spacing=2,hexpand=True)
        eco_titles.append(Gtk.Label(label='배터리 절전 모드',xalign=0,css_classes=['heading']))
        self.eco_sub=Gtk.Label(label='화면 · CPU 터보 상태 확인 중…',xalign=0,css_classes=['small'],wrap=True)
        eco_titles.append(self.eco_sub)
        eco_top.append(eco_titles)
        self.eco_btn=Gtk.Button(label='절전 켜기')
        self.eco_btn.connect('clicked',self.toggle_eco)
        eco_top.append(self.eco_btn)
        eco.append(eco_top)
        eco_btns=Gtk.Box(homogeneous=True,spacing=8)
        self.hz_btn=Gtk.Button(label='60 Hz 전환')
        self.hz_btn.connect('clicked',self.toggle_hz)
        self.turbo_btn=Gtk.Button(label='터보 끄기')
        self.turbo_btn.connect('clicked',self.toggle_turbo)
        eco_btns.append(self.hz_btn)
        eco_btns.append(self.turbo_btn)
        eco.append(eco_btns)
        self.auto_eco=Gtk.CheckButton(label='배터리 전환 시 60 Hz 자동 전환 (전원 연결 시 120 Hz 복귀)')
        self.auto_eco.set_active(read(self.auto_hz_setting,'0')=='1')
        self.auto_eco.connect('toggled',self.save_auto_hz)
        eco.append(self.auto_eco)
        box.append(eco)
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
    def save_auto_hz(self,btn):
        try:
            self.auto_hz_setting.parent.mkdir(parents=True,exist_ok=True)
            self.auto_hz_setting.write_text('1' if btn.get_active() else '0')
        except OSError: pass
    def enable_rapl(self,btn):
        if self.rapl_proc: return
        self.error=''
        btn.set_sensitive(False)
        self.rapl_proc=subprocess.Popen(['/usr/bin/pkexec','/usr/bin/bash',str(base/'setup-rapl.sh')],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def set_turbo_disabled(self,disable):
        if self.proc:
            try:
                self.proc.stdin.write(b'N' if disable else b'U')
                return
            except BrokenPipeError:
                pass
        if self.helper_proc: return
        self.error=''
        self.helper_proc=subprocess.Popen(['/usr/bin/pkexec','/usr/bin/python3','-I','-S',str(base/'control.py'),'--turbo','off' if disable else 'on'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.refresh_eco_ui()
    def toggle_hz(self,btn):
        info=self.disp_info or get_builtin_display_info()
        if not info or not info.get('can_switch'): return
        is_low=info['hz']<=info['low_hz']+5
        if set_builtin_hz(low=not is_low):
            self.error=''
        else:
            self.error='화면 주사율 변경 실패'
        self.disp_info=get_builtin_display_info()
        self.refresh_eco_ui()
    def toggle_turbo(self,btn):
        cur=read_turbo_disabled()
        if cur is None: return
        self.set_turbo_disabled(not cur)
    def toggle_eco(self,btn):
        info=self.disp_info or get_builtin_display_info()
        turbo_off=read_turbo_disabled()
        hz_low=bool(info and info['hz']<=info['low_hz']+5)
        enable_eco=not ((not info or not info.get('can_switch') or hz_low) and (turbo_off is None or turbo_off))
        if info and info.get('can_switch'):
            if not set_builtin_hz(low=enable_eco):
                self.error='화면 주사율 변경 실패'
            self.disp_info=get_builtin_display_info()
        if turbo_off is not None and turbo_off!=enable_eco:
            self.set_turbo_disabled(enable_eco)
        self.refresh_eco_ui()
    def refresh_eco_ui(self):
        info=self.disp_info
        turbo_off=read_turbo_disabled()
        busy=self.helper_proc is not None
        sub_parts=[]
        hz_low=False
        can_hz=bool(info and info.get('can_switch'))
        if info:
            sub_parts.append(f'화면 {info["hz"]} Hz')
            hz_low=info['hz']<=info['low_hz']+5
        else:
            sub_parts.append('화면 정보 없음')
        if turbo_off is True:
            sub_parts.append('터보 꺼짐')
        elif turbo_off is False:
            sub_parts.append('터보 켜짐')
        else:
            sub_parts.append('터보 제어 불가')
        self.eco_sub.set_text('  ·  '.join(sub_parts))
        self.hz_btn.set_sensitive(can_hz)
        if can_hz:
            self.hz_btn.set_label(f'{info["high_hz"]} Hz 복귀' if hz_low else f'{info["low_hz"]} Hz 전환')
        else:
            self.hz_btn.set_label('주사율 고정')
        self.turbo_btn.set_sensitive(turbo_off is not None and not busy)
        if busy:
            self.turbo_btn.set_label('터보 적용 중…')
        elif turbo_off is True:
            self.turbo_btn.set_label('터보 켜기')
        else:
            self.turbo_btn.set_label('터보 끄기')
        eco_active=(not can_hz or hz_low) and (turbo_off is None or turbo_off) and (can_hz or turbo_off is not None)
        self.eco_btn.set_sensitive((can_hz or turbo_off is not None) and not busy)
        self.eco_btn.set_label('절전 해제' if eco_active else '절전 켜기')
        if eco_active:
            self.eco_btn.add_css_class('suggested-action')
        else:
            self.eco_btn.remove_css_class('suggested-action')
    def tick(self):
        bat_w=None
        is_plugged=None
        try:
            d=fan_dir()
            core=next(p for p in Path('/sys/class/hwmon').glob('hwmon*') if read(p/'name')=='coretemp')
            for l,s in zip(self.values,[metric(core/'temp1_input',1000),metric(d/'fan1_input'),metric(d/'fan2_input')]): l.set_text(s)
            is_plugged=plugged()
            bat_info=read_battery_power()
            bat_w=bat_info.get('w')
            pd_info=read_usb_pd() if is_plugged else None
            headline,detail,tip=format_power_lines(is_plugged,bat_info,pd_info)
            self.power.set_text(headline)
            self.power_detail.set_text(detail)
            self.power_detail.set_tooltip_text(tip)
            hist_key=(is_plugged,bat_info.get('status',''))
            if hist_key!=self.power_hist_key:
                self.power_hist=[]
                self.power_hist_key=hist_key
            if bat_w is not None and bat_w>=0.3:
                self.power_hist.append(bat_w)
                if len(self.power_hist)>5:
                    self.power_hist=self.power_hist[-5:]
            avg_w=(sum(self.power_hist)/len(self.power_hist)) if self.power_hist else None
            cap_line,eta_line,cap_tip=format_battery_health(is_plugged,bat_info,avg_w)
            self.bat_cap.set_text(cap_line or '')
            self.bat_cap.set_visible(cap_line is not None)
            self.bat_cap.set_tooltip_text(cap_tip)
            self.bat_eta.set_text(eta_line or '')
            self.bat_eta.set_visible(eta_line is not None)
            self.bat_box.set_visible(bool(cap_line or eta_line))
            rapl_text,show_rapl_btn=format_rapl_line(self.rapl.sample(),is_plugged,bat_w)
            self.rapl_row.set_visible(rapl_text is not None)
            if rapl_text is not None:
                self.rapl_label.set_text(rapl_text)
            self.rapl_btn.set_visible(show_rapl_btn)
            self.rapl_btn.set_sensitive(show_rapl_btn and self.rapl_proc is None)
        except (OSError,StopIteration):
            self.power.set_text('센서 연결 확인 필요')
            self.power_detail.set_text('—')
            self.bat_box.set_visible(False)
            self.rapl_row.set_visible(False)
        if is_plugged is not None:
            if self.last_plugged is not None and is_plugged!=self.last_plugged and self.auto_eco.get_active():
                set_builtin_hz(low=not is_plugged)
                self.disp_info=get_builtin_display_info()
                if self.proc:
                    try: self.proc.stdin.write(b'U' if is_plugged else b'N')
                    except BrokenPipeError: pass
            self.last_plugged=is_plugged
        if self.rapl_proc and self.rapl_proc.poll() is not None:
            rc=self.rapl_proc.returncode
            err=(self.rapl_proc.stderr.read() or b'').decode(errors='replace').strip()
            self.rapl_proc.stdout.close()
            self.rapl_proc.stderr.close()
            self.rapl_proc=None
            if rc not in (0,126,127) and err:
                self.error='RAPL 권한 설정 실패 · '+err.splitlines()[-1]
            elif rc==0:
                self.error=''
                rapl_text,show_rapl_btn=format_rapl_line(self.rapl.sample(),bool(is_plugged),bat_w)
                self.rapl_row.set_visible(rapl_text is not None)
                if rapl_text is not None:
                    self.rapl_label.set_text(rapl_text)
                self.rapl_btn.set_visible(show_rapl_btn)
        if self.helper_proc and self.helper_proc.poll() is not None:
            rc=self.helper_proc.returncode
            err=(self.helper_proc.stderr.read() or b'').decode(errors='replace').strip()
            self.helper_proc.stdout.close()
            self.helper_proc.stderr.close()
            self.helper_proc=None
            if rc not in (0,126,127) and err:
                self.error='CPU 터보 설정 실패 · '+err.splitlines()[-1]
            elif rc==0:
                self.error=''
        if self.proc:
            done=self.proc.poll() is not None
            for line in (self.proc.stdout.read() or b'').decode(errors='replace').splitlines():
                if line.startswith('E'): self.error='CPU 팬 제어 실패  ·  '+line[1:]
                elif line.startswith('F'): self.error='CPU 팬 자동 복귀 실패 · '+line[1:]
                elif line in ('TN','TU'):
                    pass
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
        if self.tick_count%2==0 or self.disp_info is None:
            self.disp_info=get_builtin_display_info()
        self.tick_count+=1
        self.refresh_eco_ui()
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
