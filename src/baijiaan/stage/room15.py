"""One room, one contact sensor. Only verified, distinct radar frames count."""
from dataclasses import dataclass


@dataclass
class RoomWatch:
    quick: bool = False
    enabled: bool = True
    closed: bool | None = None
    last: float | None = None
    duration: int = 0
    quiet_since: float | None = None
    frames: int = 0
    epoch: int = 0
    rest_until: float = 0
    reason: str = '等待门磁和雷达'

    @property
    def window(self):
        return 30 if self.quick else 1200

    def clear(self, reason, *, forget_door=False):
        self.epoch += 1
        self.quiet_since = None
        self.frames = 0
        self.duration = 0
        self.reason = reason
        if forget_door:
            self.closed = self.last = None

    def contact(self, closed):
        self.closed = closed
        self.clear('门已关，等待有人' if closed else '门打开了，已停止观察')

    def permitted(self, now, hour):
        return self.enabled and self.closed is True and 7 <= hour < 21 and now >= self.rest_until

    def observe(self, now, hour, present, busy=False, quiet_s=None):
        if self.last is not None and (now < self.last or now - self.last > 20):
            self.clear('雷达信号中断', forget_door=True)
        self.last = now
        if not self.enabled or busy:
            self.clear('自动问安已暂停' if not self.enabled else '正在处理本次提醒')
        elif not 7 <= hour < 21:
            self.clear('夜间休息，早上 7 点恢复')
        elif now < self.rest_until:
            self.clear('刚刚问过，暂不打扰')
        elif self.closed is None:
            self.clear('等待一次开门、关门')
        elif not self.closed:
            self.clear('门开着，暂不问候')
        elif not present:
            self.clear('已离开感应区，暂不问候')
        elif quiet_s is None:
            self.clear('已检测到人，等待持续少动')
        else:
            # Both the board and this session must have observed the full interval.
            if self.quiet_since is not None and quiet_s < now-self.quiet_since-1.1:
                self.clear('活动已恢复')
            if self.quiet_since is None:
                self.quiet_since=now
            self.duration=quiet_s
            self.frames+=1
            self.reason='有人，正在观察活动变化'
            if self.evidence(self.epoch,now,hour):
                return self.epoch
        return None

    def evidence(self, epoch, now, hour):
        if (self.epoch != epoch or not self.permitted(now,hour) or self.quiet_since is None
                or self.last is None or not 0 <= now-self.last <= 20 or self.frames < 3):
            return None
        seconds = min(self.duration,int(self.last-self.quiet_since+0.02))
        if seconds < self.window:
            return None
        return f'门保持关闭，雷达连续 {self.frames} 次检测到有人，已 {seconds} 秒未见明显活动。'

    def consume(self, now):
        self.clear('本轮自动问安已结束')
        if self.quick:
            self.enabled=False
        else:
            self.rest_until=now+1800

    def view(self, now):
        return dict(enabled=self.enabled,quick=self.quick,reason=self.reason,window=self.window,
                    frames=self.frames,seconds=min(self.duration,int(self.last-self.quiet_since+0.02)) if self.quiet_since is not None else 0,
                    remaining=max(0,int(self.rest_until-now)))
