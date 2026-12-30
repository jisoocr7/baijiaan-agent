"""Single-machine stage. Only backend-confirmed operations are broadcast."""
import asyncio, time, secrets, threading
from baijiaan.stage.sensor15 import Sensor15, read_port
from baijiaan.stage.room15 import RoomWatch

ALARM={'help','danger','scene-co','scene-gas','scene-smoke'}
ACTS={'call','take','miss','retry','invite','cancelVisit','accept','arrive','decline','well','door','contact','verified','transfer','handled','safe','reply','voiceCall','voicePay'}
PRESETS={'scene-suspicious':'suspicious','scene-scam':'scam','scene-fault':'fault','scene-block':'block','scene-morning':'missed'}
FAMILY={'li','zhang','wang','chen'}

class Conflict(Exception):
    pass

class Controller:
    def __init__(self,house,c3='',s3='',standby=False,quick=False):
        self.house,self.c3,self.s3=house,c3,s3
        self.run=secrets.token_hex(8)
        self.seq=0
        self.steps=[]
        self.rev=0
        self.alert=None
        self.source='家庭演示'
        self.signals={'board':'待接入' if not c3 else '等待新帧','speaker':'浏览器' if not s3 else '小智 S3 待命','door':'','radar':'','plug':'','arrived':0}
        self.changed=asyncio.Event()
        self.lock=asyncio.Lock()
        self.stop=threading.Event()
        self.jobs=set()
        self.talking=None
        self.unit=None
        self.warmup=None
        self.standby=standby
        self.sensor=Sensor15()
        self.room=RoomWatch(quick=quick,enabled=bool(c3))
        self.pending=None
        self.mono=time.monotonic
        self.hour=lambda:time.localtime().tm_hour
        self.last_frame=None
        self.present=None
        self.signals.update(events=[],frames=0,accepted=0)

    def spawn(self,fn):
        task=asyncio.create_task(fn)
        self.jobs.add(task)
        task.add_done_callback(self.jobs.discard)
        return task

    async def close(self):
        self.stop.set()
        for job in list(self.jobs):job.cancel()
        await asyncio.gather(*self.jobs,return_exceptions=True)
        if self.unit:await self.unit.close()
        await self.house.close()

    def publish(self):
        self.seq+=1
        self.changed.set()
        self.changed=asyncio.Event()

    def view(self):
        a=self.alert or {}
        return dict(run=self.run,seq=self.seq,rev=self.rev,steps=list(self.steps),source=self.source,
                    level=a.get('level',0),status=a.get('status',''),deadline=a.get('deadline'),
                    case=a.get('alert_id',''),resolved=a.get('resolved',False),signals=self.signals.copy(),
                    armed=self.room.quiet_since is not None,room=self.room.view(self.mono()),
                    hardware=bool(self.c3),speech=bool(self.s3))

    def record(self,id,who='elder',person=''):
        self.rev+=1
        if id=='scene-daily':self.steps=[]
        self.steps.append(dict(id=id,who=who,person=person,rev=self.rev,at=time.strftime('%H:%M')))
        self.publish()

    async def start(self):
        data=await self.house.snapshot()
        self.alert=data.get('alert')
        if self.alert:raise RuntimeError('需要独立的静默家庭')
        self.record('scene-daily')
        if self.c3:self.spawn(self.capture())
        if self.s3:
            self.preload()
            if self.standby:self.spawn(self.monitor_speaker())

    async def monitor_speaker(self):
        while True:
            await asyncio.sleep(12)
            if self.lock.locked() or not self.warmup.done() or not self.warmup.result():continue
            if self.talking and not self.talking.done():continue
            if self.signals.get('speaker_online') is False:continue
            async with self.lock:
                try:
                    await asyncio.wait_for(self.unit.prepare(),4)
                    self.signals.update(speaker_online=True,speaker_seen=time.strftime('%H:%M:%S'))
                except Exception:
                    self.signals.update(speaker_online=False,speaker='音箱未响应，请检查连接')
                    await self.unit.close()
                self.publish()

    def preload(self):
        from baijiaan.stage.speaker15 import Standby
        self.signals['speaker_online']=None
        self.unit=Standby(self.s3)
        self.warmup=self.spawn(self.warm())

    async def warm(self):
        try:
            await self.unit.warm()
            if self.standby:
                if self.signals.get('voice')!='fault':self.signals.update(speaker='正在检查音箱连接')
                self.publish()
                await self.unit.prepare()
                self.signals.update(speaker_online=True,speaker_seen=time.strftime('%H:%M:%S'))
                if self.signals.get('voice')!='fault':self.signals.update(speaker='音箱已就绪')
                self.publish()
            return True
        except Exception:
            await self.unit.close()
            self.signals.update(speaker_online=False,speaker='音箱预备未完成，请检查连接')
            self.publish()
            return False

    async def speaker_fault(self,reason):
        self.signals.update(voice='fault',speaker=reason,notice=reason)
        self.source='音箱自检'
        self.room.clear('音箱需要检查')
        self.record('speakerFault15')

    def active(self):
        return self.alert and not self.alert['resolved']

    def timer(self):
        a=self.alert
        if a and a.get('deadline') and not a['resolved']:
            self.spawn(self.expire(a['alert_id'],a['deadline']))

    async def expire(self,aid,deadline):
        # The service owns the transition; never infer an escalation from elapsed time.
        await asyncio.sleep(max(0,deadline-time.time()+.1))
        while self.active() and self.alert['alert_id']==aid and self.alert.get('deadline')==deadline:
            try:
                async with self.lock:
                    await self.refresh()
            except Exception:
                self.signals['notice']='等待后端重连'
                self.publish()
            await asyncio.sleep(.7)

    async def refresh(self):
        if not self.active():return
        a=(await self.house.snapshot()).get('alert')
        if not a or a['alert_id']!=self.alert['alert_id']:raise Conflict('提醒有变化，请重新连接')
        if a['version']==self.alert['version']:return
        self.alert=a
        step={2:'phone15',3:'timeout',4:'community15'}.get(a['level'])
        if a.get('resolved') or not step:raise Conflict('请重新核对当前事件')
        self.record(step)
        self.timer()

    def proof(self,epoch):
        if self.active() or self.present is not True:return None
        return self.room.evidence(epoch,self.mono(),self.hour())

    async def auto_check(self,epoch):
        try:
            async with self.lock:
                if self.proof(epoch):await self.begin('physical',epoch)
        except Exception as exc:
            print('实机问安未启动',type(exc).__name__,flush=True)
            self.room.clear('未收到问安回执，请检查服务')
            self.publish()

    async def begin(self,id,epoch=None):
        if self.talking and not self.talking.done():
            raise Conflict('音箱还在完成上一次问安')
        if id in ('remote11','new'):
            from baijiaan.stage.plug_window import replay
            trace=replay()
            if trace['result']!='online_no_heat' or not trace['bridge_live']:
                raise Conflict('记录缺失或已有用电活动，未启动问安')
            await self.house.sensor('power',{'power_w':trace['watts'],'online':True,'is_real_hardware':False})
            self.signals['plug']=f"{trace['seconds']} 秒 · {trace['reports']} 次更新 · {trace['watts']:g} W"
            source='插座模拟回放'
        elif id=='radar11':
            reader=Sensor15()
            for i in range(8):
                line=f'[采集] 雷达无人 运动 0 静止 0 帧 {10+i}'
                events=reader.feed(line,15*i)
                if len(events)!=1 or events[0]['kind']!='presence' or events[0]['present']:
                    raise Conflict('门磁雷达数据未通过自检')
            if not self.c3:
                await self.house.sensor('presence',{'occupied':False,'energy':0,'is_real_hardware':False})
            source='门磁雷达模拟'
        elif id=='physical':
            if not self.proof(epoch):return
            source='实机 · 门磁与雷达'
        else:raise Conflict('未知问安来源')
        if id!='physical':self.room.clear('正在进行其他问安')
        before=self.rev
        if self.s3:
            for key in ('diagnosis','check','notice'):self.signals.pop(key,None)
            self.signals.update(voice='prepare',speaker='小安正在准备')
            self.publish()
            try:
                if not await self.warmup:
                    if before==self.rev:await self.speaker_fault('问安准备未完成，请检查音箱和本机识别')
                    self.preload()
                    return
                await self.unit.prepare()
            except Exception:
                await self.unit.close()
                self.preload()
                if before==self.rev:await self.speaker_fault('音箱未完成启动，请检查 MCU 连接')
                return
            if before!=self.rev or (id=='physical' and not self.proof(epoch)):
                self.signals.update(voice='idle',speaker='小智 S3 待命')
                self.publish()
                return
        try:
            if id=='physical':
                evidence=self.proof(epoch)
                a=await self.house.room_check(lambda:self.proof(epoch),self.room.quick)
                if not a:
                    if self.s3:self.signals.update(voice='idle',speaker='小智 S3 待命')
                    self.publish()
                    return
                self.room.consume(self.mono())
                self.signals.update(proof=evidence,plug='')
                self.signals['events']=([time.strftime('%H:%M:%S')+'  自动问安']+self.signals['events'])[:8]
            else:
                self.signals.pop('proof',None)
                a=(await self.house.act('start')).get('alert')
        except Exception:
            if self.s3:
                await self.unit.close()
                self.preload()
            raise
        if self.rev!=before or not a or a['status']!='WAITING_ELDER_REPLY':raise Conflict('未收到问安回执，请检查当前提醒')
        self.source=source
        self.signals.pop('notice',None)
        if self.s3:self.signals.update(speaker='小智 S3 准备中',voice='prepare')
        self.alert=a
        self.record('radar11' if id in ('radar11','physical') else 'remote11')
        self.timer()
        if self.s3:self.talking=self.spawn(self.ask_speaker(a['alert_id']))

    async def ask_speaker(self,aid):
        reuse=False
        def current():
            return (self.active() and self.alert['alert_id']==aid and
                    self.alert['category']=='morning_anomaly' and self.alert['level']<3)
        def report(step):
            if not current():return
            self.signals.update(voice=step,speaker={'play':'小安正在问候','listen':'小安在听，请直接回答','decode':'正在识别回答'}[step])
            self.publish()
        try:
            answer=await self.unit.ask(report)
            self.signals['check']='音箱回执已收'
            if answer=='help':
                await self.action('help','elder',source='小智 S3 求助')
            elif not current():return
            elif answer=='safe':
                await self.action('reply','elder',reply='我没事',rev=self.rev)
                if not (self.alert and self.alert['alert_id']==aid and self.alert.get('resolved')):return
                self.signals.update(voice='thanks',speaker='小安正在回应')
                self.publish()
                try:await self.unit.thank()
                except Exception:
                    self.signals.update(voice='ack_failed',speaker='已确认平安，语音回复未完成')
                    self.publish()
                    return
            reuse=True
            self.signals.update(voice=answer,speaker={'safe':'听到报平安','silent':'暂未听到回应','unclear':'没有听清','help':'听到求助'}[answer])
        except Conflict:
            self.signals.update(voice='pending',speaker='请核对本次问安进度')
        except Exception as exc:
            if not current():return
            import traceback
            frame=traceback.extract_tb(exc.__traceback__)[-1]
            code=str(exc) if str(exc).startswith('error_') and str(exc).isascii() and str(exc).replace('_','').isalnum() else type(exc).__name__+' '+frame.name+' '+str(frame.lineno)
            self.signals['diagnosis']=code
            print('本轮问安诊断',code,flush=True)
            where={'prepare':'问候播放','play':'音箱播放','listen':'收音','decode':'本机识别'}.get(self.signals.get('voice'),'问安')
            reason=where+('超时，本次问安已暂停' if isinstance(exc,TimeoutError) else '未完成，本次问安已暂停')
            if code.startswith('error_MicSilentFault_'):reason='麦克风没有有效输入，请检查接线'
            if code.startswith('error_MicClipFault_'):reason='麦克风声音过大，请离远一些'
            if code.startswith('error_MicDropFault_'):reason='麦克风信号不连续，请检查接线'
            async with self.lock:
                if current():
                    await self.house.act('reset')
                    if not current():return
                    self.alert=None
                    await self.speaker_fault(reason)
        finally:
            if not reuse:
                await self.unit.close()
                if not self.stop.is_set():self.preload()
        self.publish()

    async def action(self,id,who='elder',person='',reply='',rev=None,source=''):
        if id in ALARM:
            # No lock or model wait in front of distress.
            result=await self.house.act(id.removeprefix('scene-'))
            a=result.get('alert')
            if not a or a['level']!=4 or a.get('resolved'):raise Conflict('紧急提醒未确认')
            self.alert=a
            self.source=source or ('主动求助' if id in ('help','danger') else '报警模拟')
            self.room.clear('紧急提醒优先')
            self.record(id,who,person)
            return
        async with self.lock:
            if self.active() and self.alert.get('deadline') and time.time()>=self.alert['deadline']:
                await self.refresh()
            if rev!=self.rev:raise Conflict('处理进度已变化，请核对后再操作')
            version=self.rev
            if id in ('arm15','pause15'):
                if not self.c3 or self.active():raise Conflict('请先接入设备并处理当前提醒')
                self.room.enabled=id=='arm15'
                self.room.clear('等待雷达确认有人' if self.room.enabled else '自动问安已暂停')
                self.publish()
                return
            if id in ('scene-daily','repair'):
                if self.talking and not self.talking.done():
                    self.talking.cancel()
                    await asyncio.gather(self.talking,return_exceptions=True)
                if self.s3:self.signals.update(voice='idle',speaker='小智 S3 待命')
                await self.house.act('reset')
                if self.rev!=version:raise Conflict('已出现新的提醒')
                self.alert=None
                self.source='家庭演示'
                self.room.clear('等待新的活动记录')
                self.signals.pop('proof',None)
                self.signals['plug']=''
                self.signals.pop('notice',None)
                self.signals.pop('diagnosis',None)
                self.signals.pop('check',None)
                self.record('scene-daily')
                return
            if id in ('remote11','radar11','new'):
                if self.active():raise Conflict('先核实当前提醒')
                await self.begin(id)
                return
            if id in PRESETS or id in ('voiceCall','voicePay'):
                if self.active():raise Conflict('当前提醒尚未结束，请先联系家人')
                op=PRESETS.get(id,id)
            elif id in ACTS:
                if not self.active():raise Conflict('没有待处理的家庭提醒')
                if id=='invite' and person not in FAMILY:raise Conflict('请选择联系人')
                if id=='reply' and not reply:raise Conflict('等待本人回应')
                op=id
            else:raise Conflict('请在三端联动页选择场景')
            data=await self.house.act(op,person,reply)
            if self.rev!=version:raise Conflict('已出现新的提醒')
            a=data.get('alert')
            if id=='reply' and (not a or not a.get('resolved')):
                if a and a.get('status')=='ESCALATED_AFTER_DISTRESS_REPLY':
                    self.alert=a;self.record('help');return
                raise Conflict('还没确认平安，请再说一遍')
            if id in ('safe','verified','transfer','handled') and not (a and a['resolved']):
                raise Conflict('后端未确认结案')
            if id in PRESETS or id in ('voiceCall','voicePay'):
                self.source='本人主动求证' if id.startswith('voice') else '情景模拟'
            self.alert=a
            self.record(id,who,person)
            self.timer()

    async def physical(self,event):
        kind=event['kind']
        tag={'sos':'求助按键','co_test':'模拟报警','open':'门开','closed':'门关','fault':'信号中断','recovered':'雷达恢复','arrival':'到家问候'}.get(kind)
        if kind=='presence':
            self.signals['frames']+=1
            self.signals['energy']=event['energy']
            self.signals['last']=time.strftime('%H:%M:%S')
            if self.present!=event['present']:tag='检测到有人' if event['present'] else '检测到无人'
        if tag:
            self.signals['events']=([time.strftime('%H:%M:%S')+'  '+tag]+self.signals['events'])[:8]
        if kind in ('sos','co_test'):
            await self.action('help' if kind=='sos' else 'scene-co',source='C3 · 实物按键' if kind=='sos' else 'C3 · 模拟报警')
            return
        if kind=='fault':
            self.room.clear('雷达信号中断',forget_door=True)
            self.last_frame=None
            self.present=None
            self.signals.update(board='设备待检查',radar='信号中断',door='')
        elif kind=='presence':
            self.last_frame=self.mono()
            self.present=event['present']
            self.signals.update(board='C3 在线',radar='有人' if self.present else '无人')
            extra={k:event[k] for k in ('frame_seq','moving_energy','static_energy') if k in event}
            if not self.present or 'quiet_s' not in event:self.room.clear('未见持续少动')
            await self.house.sensor('presence',{'occupied':self.present,'energy':event['energy'],'is_real_hardware':True,**extra})
            if len(extra)==3:
                self.signals['frame_seq']=event['frame_seq']
                epoch=self.room.observe(self.last_frame,self.hour(),self.present,bool(self.active()),event.get('quiet_s'))
                if epoch is not None and (not self.pending or self.pending.done()):
                    self.pending=self.spawn(self.auto_check(epoch))
        elif kind in ('open','closed'):
            self.room.contact(kind=='closed')
            self.signals['door']='门开' if kind=='open' else '门关'
            await self.house.sensor('door_open',{'is_open':kind=='open','is_real_hardware':True})
        elif kind=='arrival' and not self.active():
            self.signals['arrived']=int(time.time()*1000)
        if kind in ('presence','open','closed'):self.signals['accepted']+=1
        self.publish()

    async def capture(self):
        loop=asyncio.get_running_loop()
        def hand(events):
            for event in events:
                future=asyncio.run_coroutine_threadsafe(self.physical(event),loop)
                future.result(timeout=6)
        def line(raw):
            hand(self.sensor.feed(raw,time.monotonic()))
        def tick():
            now=time.monotonic()
            hand(self.sensor.tick(now))
        try:
            await asyncio.to_thread(read_port,self.c3,line,tick,self.stop)
        except Exception:
            await self.physical({'kind':'fault'})
