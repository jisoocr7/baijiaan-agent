"""Offline. Recreate a slow speaker startup without touching either COM port."""
import sys, asyncio, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from baijiaan.stage.controller15 import Controller
from baijiaan.stage import speaker15

class Speaker:
    def __init__(self,_):
        self.ready=asyncio.Event()
        self.loading=asyncio.Event()
        self.heard=asyncio.Event()
        self.go=asyncio.Event()
    async def warm(self):pass
    async def prepare(self):
        self.loading.set()
        await self.ready.wait()
    async def ask(self,progress):
        progress('play')
        progress('listen')
        self.heard.set()
        await self.go.wait()
        progress('decode')
        if self.answer=='timeout':raise TimeoutError
        return self.answer
    async def close(self):pass
    async def thank(self):self.thanked=True

class House:
    def __init__(self):self.ops=[]
    async def close(self):pass
    async def snapshot(self):return {}
    async def sensor(self,*args):pass
    async def act(self,op,*args):
        self.ops.append(op)
        if op=='reset':return {}
        return {'alert':dict(alert_id=op if op=='help' else 'one',category='sos' if op=='help' else 'morning_anomaly',
            level=4 if op=='help' else 1,resolved=op=='reply',status='WAITING_ELDER_REPLY')}

class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        p=patch.object(speaker15,'Standby',Speaker);p.start();self.addCleanup(p.stop)
        self.c=Controller(House(),s3='COM99')
        await self.c.start()
        self.addAsyncCleanup(self.c.close)
        self.s=self.c.unit

    async def begin(self):
        c=self.c
        pending=asyncio.create_task(c.action('radar11',rev=c.rev))
        await asyncio.wait_for(self.s.loading.wait(),1)
        self.assertEqual(c.house.ops,[])
        self.assertFalse(c.active())
        self.s.ready.set()
        await pending
        await asyncio.wait_for(self.s.heard.wait(),1)
        self.assertEqual(c.signals['voice'],'listen')
        self.assertEqual(c.house.ops,['start'])

    async def finish(self,answer):
        self.s.answer=answer
        self.s.go.set()
        await self.c.talking

    async def test_preparation_excluded(self):
        await self.begin()
        await self.finish('safe')
        self.assertTrue(self.c.view()['resolved'])
        self.assertEqual(self.c.house.ops,['start','reply'])
        self.assertTrue(self.s.thanked)

    async def test_timeout_is_device_fault(self):
        await self.begin()
        await self.finish('timeout')
        self.assertEqual(self.c.house.ops,['start','reset'])
        self.assertIn('超时',self.c.signals['speaker'])
        self.assertEqual(self.c.steps[-1]['id'],'speakerFault15')

    async def test_new_emergency_takes_priority(self):
        await self.begin()
        await self.c.action('help')
        await self.finish('safe')
        self.assertEqual(self.c.view()['level'],4)
        self.assertEqual(self.c.house.ops,['start','help'])

    async def test_silent_not_confirmed(self):
        await self.begin()
        await self.finish('silent')
        self.assertTrue(self.c.active())
        self.assertEqual(self.c.house.ops,['start'])

    async def test_spoken_help(self):
        await self.begin()
        await self.finish('help')
        self.assertEqual(self.c.view()['level'],4)
        self.assertEqual(self.c.house.ops,['start','help'])

if __name__=='__main__':unittest.main(verbosity=2)
