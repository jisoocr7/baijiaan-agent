import math

def number(x):
    return type(x) in (int,float) and math.isfinite(x)
class Window:
    def __init__(self):
        self.first=self.last=self.stamp=self.report=self.watts=None
        self.count=0
        self.reports={}
        self.fault=self.heated=False
    def add(self,p,arrival,wall):
        if self.first is None:self.first=arrival
        if self.last is not None and arrival-self.last>6:self.fault=True
        self.last=arrival
        self.count+=1
        ts,report,w=p.get('ts'),p.get('reported'),p.get('power_w')
        valid=(p.get('online') is True and p.get('quality')=='ok' and p.get('source') in ('miio','ha')
               and all(number(v) for v in (ts,report,w)) and 0<=w<=10000 and -2<=wall-ts<=6
               and -2<=ts-report<=15 and -2<=wall-report<=15
               and (self.stamp is None or ts>=self.stamp) and (self.report is None or report>=self.report)
               and (report not in self.reports or self.reports[report]==w))
        if p.get('source')=='ha':
            valid=valid and p.get('ha_quality')=='ok' and p.get('ha_reported')==report
        self.watts=w if valid else None
        if not valid:self.fault=True;return
        self.stamp,self.report=ts,report
        self.reports[report]=w
        if w>=1000:self.heated=True
        elif w>=5:self.fault=True
    def result(self,now,wall):
        if self.heated:return 'heated'
        if (self.fault or self.first is None or now-self.first<100 or now-self.last>6 or
            len(self.reports)<2 or not -2<=wall-self.report<=15):return 'check_device'
        return 'online_no_heat'
    def view(self,now,wall):
        elapsed=0 if self.first is None else now-self.first
        return dict(packets=self.count,reports=len(self.reports),watts=self.watts,
                    bridge_live=self.last is not None and now-self.last<=6,
                    seconds=max(0,min(100,int(elapsed))),result=self.result(now,wall) if elapsed>=100 else None)

def replay():
    # Synthetic low-load trace. No device identifiers or household history.
    w=Window()
    for t in range(1000,1101,4):
        w.add(dict(ts=t, reported=t, power_w=0.2, online=True, quality="ok", source="ha", ha_quality="ok", ha_reported=t),t,t)
    return w.view(1100,1100)
