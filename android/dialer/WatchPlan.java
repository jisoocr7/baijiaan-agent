package cn.baijiaan.dialer;

import java.util.HashSet;
import java.util.Set;

/** In-memory for one 75-minute session. Never persist invitation or incident IDs. */
final class WatchPlan {
    static final int KEEP=0, SHOW=1, CLEAR=2;
    static final long WINDOW=75L*60*1000;
    static final int URGENT=5, HELP=4, CHECK=3, REPORT=2, FAULT=1;
    private final Set<String> announced=new HashSet<>();
    private String ringing="", displayed="";
    private int priority;

    // Null ID on older servers means one uninterrupted incoming=true interval.
    int call(boolean incoming,String id,boolean localCall){
        String key=incoming && !localCall ? (id==null||id.isEmpty()?"legacy":id) : "";
        if(ringing.equals(key))return KEEP;
        ringing=key;
        return key.isEmpty()?CLEAR:SHOW;
    }

    static final class Frame {
        private final Set<String> open=new HashSet<>();
        private String best="";
        private int priority;
        private void add(String event,int rank,Set<String> announced){
            String key=event+"/"+rank;
            open.add(key);
            if(!announced.contains(key)&&rank>priority){
                best=key;
                priority=rank;
            }
        }
    }
    // Read receipts acknowledge a board event, not a subsequent escalation or helper report.
    void incident(Frame frame,String event,int kind,String visit,boolean due,boolean read){
        if(read&&(kind==4||kind==5))announced.add(event+"/"+(kind==4?HELP:CHECK));
        if("urgent".equals(visit))frame.add(event,URGENT,announced);
        else if("safe".equals(visit))frame.add(event,REPORT,announced);
        else if(!read && (kind==4||kind==5&&due))frame.add(event,kind==4?HELP:CHECK,announced);
    }
    void board(Frame frame,String event,int kind,boolean live,int source,boolean fresh,
               boolean read,boolean legacy){
        if(!live||read||!(source==1||source==3))return;
        if(kind==6)frame.add(event,FAULT,announced);
        // With care enabled, only its committed cases may start help or check alerts:
        // a resolved help can still be the latest hardware snapshot.
        else if(legacy && (kind==4||kind==5&&fresh))
            incident(frame,event,kind,"",true,false);
    }
    int update(Frame frame){
        boolean clear=!displayed.isEmpty()&&!frame.open.contains(displayed);
        if(clear){displayed="";priority=0;}
        if(frame.priority>=priority && !frame.best.isEmpty() && announced.add(frame.best)){
            displayed=frame.best;
            priority=frame.priority;
            return SHOW;
        }
        return clear?CLEAR:KEEP;
    }
    int priority(){return priority;}
}
