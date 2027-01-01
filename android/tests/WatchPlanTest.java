package cn.baijiaan.dialer;

import static cn.baijiaan.dialer.WatchPlan.*;

public final class WatchPlanTest {
    private static Frame row(WatchPlan p,String event,int kind,String visit,boolean due,boolean ack){
        Frame f=new Frame();
        p.incident(f,event,kind,visit,due,ack);
        return f;
    }
    public static void main(String[] args){
        assert WINDOW==1800000L;
        WatchPlan p=new WatchPlan();
        assert p.call(false,"",false)==KEEP;
        assert p.call(true,"",false)==SHOW;
        assert p.call(true,"",false)==KEEP;
        assert p.call(false,"",false)==CLEAR;
        assert p.call(true,"a",false)==SHOW;
        assert p.call(true,"a",false)==KEEP;
        assert p.call(true,"b",false)==SHOW;
        assert p.call(true,"b",true)==CLEAR;
        assert p.call(true,"c",true)==KEEP;
        assert p.call(false,"",false)==KEEP;
        assert p.update(row(p,"board-10",5,"",false,false))==KEEP;
        assert p.update(row(p,"board-10",5,"",true,false))==SHOW;
        assert p.priority()==CHECK;
        assert p.update(row(p,"board-10",5,"",true,true))==CLEAR;
        assert p.update(row(p,"board-10",4,"",true,false))==SHOW;
        assert p.priority()==HELP;
        assert p.update(row(p,"board-10",4,"",true,false))==KEEP;
        assert p.update(row(p,"board-10",4,"",true,true))==CLEAR;
        assert p.update(row(p,"board-10",4,"urgent",true,true))==SHOW;
        assert p.priority()==URGENT;
        Frame many=row(p,"board-10",4,"urgent",true,true);
        p.incident(many,"morning-b",5,"",true,false);
        assert p.update(many)==KEEP;
        assert p.update(row(p,"morning-b",5,"",true,false))==SHOW;
        assert p.priority()==CHECK;
        assert p.update(row(p,"morning-b",5,"safe",true,true))==SHOW;
        assert p.priority()==REPORT;
        assert p.update(new Frame())==CLEAR;
        assert p.update(row(p,"board-10",4,"",true,false))==KEEP;
        Frame invalid=new Frame();
        p.board(invalid,"stale",4,false,1,true,false,true);
        p.board(invalid,"bench",4,true,2,true,false,true);
        p.board(invalid,"bench",4,true,0,true,false,true);
        p.board(invalid,"frozen",5,true,1,false,false,true);
        p.board(invalid,"read",4,true,1,true,true,true);
        p.board(invalid,"resolved",4,true,1,true,false,false);
        assert p.update(invalid)==KEEP;
        Frame fault=new Frame();
        p.board(fault,"bad",6,true,1,false,false,false);
        assert p.update(fault)==SHOW && p.priority()==FAULT;
        Frame help=new Frame();
        p.board(help,"button",4,true,3,false,false,true);
        assert p.update(help)==SHOW && p.priority()==HELP;
        assert p.update(help)==KEEP;
        WatchPlan next=new WatchPlan();
        assert next.update(row(next,"board-1",4,"",true,true))==KEEP;
        // New board snapshot no longer carries the previous SOS receipt.
        assert next.update(row(next,"board-1",4,"",true,false))==KEEP;
        assert next.update(row(next,"board-2",4,"",true,false))==SHOW;
        assert next.update(row(next,"board-1",4,"urgent",true,true))==SHOW;
        System.out.println("PASS session bound, SOS, escalation, grace, receipts, source, freshness, fault, voice ID, call dismissal");
    }
}
