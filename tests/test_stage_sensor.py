"""Offline contract for the RC15 C3 adapter. No COM device or HTTP receiver needed."""
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch


from baijiaan.stage import sensor15 as module
from baijiaan.stage.sensor15 import Sensor15, read_port

OPEN = '[采集] 门开'
CLOSE = '[采集] 门关'
SOS = '[采集] SOS'
OFF = '[采集] 雷达断流'
BOOT = '[百家安] C3 启动'


def frame(n, occupied=True, moving=2, still=51):
    return f"[采集] 雷达{'有' if occupied else '无'}人 运动 {moving} 静止 {still} 帧 {n}"


def kinds(events):
    return [event['kind'] for event in events]


class Reader(unittest.TestCase):
    def setUp(self):
        self.sensor = Sensor15()
        self.feed = self.sensor.feed

    def test_door_then_new_occupied_once(self):
        self.assertEqual(self.feed(frame(1,False), 0), [dict(kind='presence', present=False, energy=51,
                         frame_seq=1,moving_energy=2,static_energy=51)])
        self.assertEqual(kinds(self.feed(OPEN,1)), ['open'])
        self.assertEqual(kinds(self.feed(frame(2),2)), ['presence'])
        self.assertEqual(kinds(self.feed(CLOSE,3)), ['closed'])
        self.assertEqual(self.feed(frame(2),4), [])
        self.assertEqual(kinds(self.feed(frame(3,False),5)), ['presence'])
        self.assertEqual(kinds(self.feed(frame(4),6)), ['presence','arrival'])
        self.feed(CLOSE,7)
        self.assertEqual(kinds(self.feed(frame(5),8)), ['presence'])
        self.feed(OPEN,9)
        self.feed(CLOSE,10)
        self.assertEqual(kinds(self.feed(frame(6),11)), ['presence','arrival'])

    def test_missing_or_out_of_order(self):
        self.feed(OPEN,0)
        self.feed(CLOSE,1)
        self.assertEqual(kinds(self.feed(frame(6),2)), ['presence'])
        self.feed(CLOSE,3)
        self.assertEqual(kinds(self.feed(frame(7),4)), ['presence'])
        self.feed(OPEN,5)
        self.assertEqual(kinds(self.feed(frame(8),6)), ['presence'])
        self.feed(CLOSE,7)
        self.feed(OPEN,8)
        self.assertEqual(kinds(self.feed(frame(9),9)), ['presence'])

    def test_stale_door_sequence(self):
        self.feed(frame(1),0)
        self.feed(OPEN,1)
        self.feed(frame(2),15)
        self.feed(CLOSE,22)
        self.assertEqual(kinds(self.feed(frame(3),23)), ['presence'])
        self.feed(OPEN,24)
        self.feed(CLOSE,25)
        self.feed(frame(4,False),35)
        self.assertEqual(kinds(self.feed(frame(5),46)), ['presence'])

    def test_fault_not_absence(self):
        self.assertEqual(self.sensor.tick(1), [])
        self.assertEqual(self.sensor.tick(21), [])
        self.assertEqual(self.sensor.tick(21.1), [dict(kind='fault')])
        self.assertEqual(self.sensor.tick(99), [])
        self.assertEqual(kinds(self.feed(frame(3),100)), ['recovered','presence'])
        self.feed(OPEN,101)
        self.feed(CLOSE,102)
        self.assertEqual(kinds(self.feed(OFF,103)), ['fault'])
        self.assertEqual(self.feed(OFF,104), [])
        self.assertEqual(self.feed(frame(3),105), [])
        self.assertEqual(kinds(self.feed(frame(4),106)), ['recovered','presence'])

    def test_duplicate_and_invalid_never_count_as_fresh(self):
        self.feed(frame(10),0)
        self.feed(OPEN,2)
        self.feed(CLOSE,3)
        self.assertEqual(self.feed(frame(10),15), [])
        self.assertEqual(kinds(self.feed(frame(10),21)), ['fault'])
        for raw in (frame(12,False,101),frame(13,False,1,-2),frame(2**32,False),
                    frame(0,False),frame('9'*500,False),frame(12,False)+' extra'):
            self.assertNotIn('presence', kinds(self.feed(raw,22)))
        self.assertEqual(kinds(self.feed(frame(15),23)), ['recovered','presence'])

    def test_rollback_restart_and_wrap(self):
        self.feed(frame(100),0)
        self.feed(OPEN,1)
        self.feed(CLOSE,2)
        self.assertEqual(kinds(self.feed(frame(1),3)), ['fault'])
        self.assertEqual(kinds(self.feed(frame(2),4)), ['recovered','presence'])
        self.feed(OPEN,5)
        self.feed(CLOSE,6)
        self.assertEqual(kinds(self.feed(BOOT,7)), ['fault'])
        self.assertEqual(kinds(self.feed(frame(2**32-1),8)), ['recovered','presence'])
        self.assertEqual(kinds(self.feed(frame(0),9)), ['presence'])
        self.assertEqual(kinds(self.feed(frame(1),10)), ['presence'])

    def test_rc7_boot_drops_pending_open(self):
        self.feed(frame(1),0)
        self.feed(OPEN,1)
        self.assertEqual(kinds(self.feed('[百家安] RC7 三路 C3 启动',2)), ['fault'])
        self.feed(CLOSE,3)
        self.assertEqual(kinds(self.feed(frame(2),4)), ['recovered','presence'])

    def test_initial_boot_gets_one_warmup_window(self):
        self.assertEqual(self.feed(BOOT,0), [])
        self.assertEqual(kinds(self.feed(frame(1),1)), ['presence'])

    def test_sos_separate_and_co_always_test(self):
        self.feed(frame(1),0)
        self.assertEqual(self.feed(SOS,100)[0], dict(kind='sos'))
        self.assertEqual(self.feed('[采集] CO模拟',101)[0], dict(kind='co_test'))
        self.assertEqual(self.feed('[HTTP 200] 已接收',102), [])
        self.assertEqual(self.feed('text '+SOS,103), [])
        self.assertEqual(self.feed('[采集] CO',104), [])

    def test_real_capture_format(self):
        self.assertEqual(self.feed(frame(67,True,100,0)+'\r\n',1),
                         [dict(kind='presence',present=True,energy=100,frame_seq=67,moving_energy=100,static_energy=0)])
        self.assertEqual(self.feed(frame(68,False,0,0),2),
                         [dict(kind='presence',present=False,energy=0,frame_seq=68,moving_energy=0,static_energy=0)])

    def test_no_implicit_or_url_connection(self):
        with patch.object(module, '_serial') as load:
            for port in ['',None,'COM0','tcp://test','COM1\n','auto']:
                with self.assertRaises(ValueError): read_port(port, None, None, threading.Event())
            stop = threading.Event()
            stop.set()
            read_port('COM23', None, None, stop)
            load.assert_not_called()

    def test_fragmented_utf8_overrun_and_close(self):
        stop = threading.Event()
        lines,ticks=[],[]
        encoded = (frame(23)+'\r\n').encode()
        chunks = iter([encoded[:3], b'', encoded[3:], b'X'*512,(SOS+'\n').encode(),
                       b'\xff\n',b'[HTTP 200]\n',(SOS+'\n').encode()])
        def read_until(*args, **kwargs):
            next_chunk=next(chunks,None)
            if next_chunk is None:
                stop.set()
                return b''
            return next_chunk
        with patch.object(module, '_serial') as load:
            port = load.return_value.Serial.return_value
            port.read_until.side_effect=read_until
            read_port('com21', lines.append, lambda:ticks.append(True), stop)
            self.assertEqual(port.port,'COM21')
            self.assertFalse(port.dtr or port.rts)
            port.close.assert_called_once()
            port.write.assert_not_called()
        self.assertEqual(lines,[frame(23),SOS])
        self.assertGreaterEqual(len(ticks),4)


if __name__=='__main__': unittest.main(verbosity=2)
