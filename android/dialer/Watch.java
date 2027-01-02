package cn.baijiaan.dialer;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.os.*;
import java.text.DateFormat;
import java.util.Date;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Explicitly started 75-minute listening window. Only live calls request full-screen presentation. */
public final class Watch extends Service {
    private static final int SYNC=10, EVENT=11, EXPIRED=12, INCOMING=13;
    static volatile String status="未开启接收";
    private static volatile Watch current;
    private Attention attention;
    static void silence(){if(current!=null)current.attention.stop();}
    static boolean audible(){return current!=null&&current.attention.active();}
    private String incomingId="", familyLink;
    // Read only on the main thread. Stream frames are summaries, never case details.
    static final class Summary {
        final JSONObject care, board;
        Summary(JSONObject c,JSONObject b){care=c;board=b==null?new JSONObject():b;}
    }
    private Summary summary;
    static Summary freshSummary(String link){
        Watch w=current;
        if(w==null||w.stream==null||!w.stream.fresh()||!link.equals(w.familyLink)||
                SystemClock.elapsedRealtime()>=w.end)return null;
        return w.summary;
    }
    static boolean ringing(String id){return current!=null&&id!=null&&!id.isEmpty()&&id.equals(current.incomingId)&&!VoiceService.active();}
    static boolean active(){return current!=null;}
    static void dismissIncoming(Context c){
        if(current!=null)current.restoreStatus();
        else c.getSystemService(NotificationManager.class).cancel(INCOMING);
    }
    private boolean showingCall;
    private void restoreStatus(){
        incomingId="";
        attention.clear(true);
        if(showingCall){
            showingCall=false;
            startForeground(SYNC,message(status,SYNC));
        }
        manager.cancel(INCOMING);
    }

    private final ScheduledExecutorService pool=Executors.newSingleThreadScheduledExecutor();
    private final Handler main=new Handler(Looper.getMainLooper());
    private final WatchPlan plan=new WatchPlan();
    private final WatchStats stats=new WatchStats();
    private NotificationManager manager;
    private PowerManager.WakeLock wake;
    private WatchFeed feed;
    private WatchStream stream;
    private long end;
    private int failures;
    private String previous="",latest="";
    private final Runnable timeout=()->finish("本轮 75 分钟接收已结束");

    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        manager=getSystemService(NotificationManager.class);
        attention=new Attention(this);
        Notice.channels(this);
    }
    private Notification message(String content,int kind){return message(content,kind,true);}
    private Notification message(String content,int kind,boolean callStyle){
        boolean ongoing=kind==SYNC,call=kind==INCOMING;
        String channel=ongoing?Notice.SYNC:call?Notice.CALL:Notice.ALERT;
        String title=ongoing?"百家安 · 正在接收":call?"百家安 · 语音来电":"百家安 · 家庭提醒";
        Intent back=new Intent(this,Home.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent open=PendingIntent.getActivity(this,kind,back,PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b=new Notification.Builder(this,channel)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle(title).setContentText(content)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setOngoing(ongoing).setAutoCancel(!ongoing).setContentIntent(open);
        if(ongoing)b.setGroup("connection").setOnlyAlertOnce(true).addAction(new Notification.Action.Builder(null,"停止接收",
                PendingIntent.getService(this,1,new Intent(this,Watch.class).setAction("stop"),
                        PendingIntent.FLAG_IMMUTABLE)).build());
        else{
            b.setCategory(call?Notification.CATEGORY_CALL:Notification.CATEGORY_REMINDER)
                .setPublicVersion(new Notification.Builder(this,channel)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("百家安").setContentText(call?"语音来电，解锁后接听":"收到提醒，解锁后查看")
                    .setContentIntent(open).build());
            if(kind==EVENT&&plan.priority()>=WatchPlan.HELP){
                // The visible version never includes names, family status or visit details.
                b.setVisibility(Notification.VISIBILITY_PUBLIC)
                    .setContentTitle("百家安 · 紧急提醒")
                    .setContentText("请解锁查看，并尽快联系家人")
                    .setCategory(Notification.CATEGORY_MESSAGE);
            }
            if(call){
                b.setTimeoutAfter(45000).setGroup("family.voice").setVisibility(Notification.VISIBILITY_PUBLIC);
                if(incomingId.matches("[a-f0-9]{24}")&&Incoming.mayPresent(this)){
                    Intent page=new Intent(this,Incoming.class)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS)
                        .setAction("show."+incomingId).putExtra("invitation",incomingId);
                    b.setFullScreenIntent(PendingIntent.getActivity(this,15,page,PendingIntent.FLAG_IMMUTABLE),true);
                    trace("call-fullscreen-request");
                }else trace("call-card-only");
                if(callStyle&&Build.VERSION.SDK_INT>=31&&incomingId.matches("[a-f0-9]{24}")){
                    Intent answer=new Intent(this,Answer.class).setAction("answer."+incomingId).putExtra("invitation",incomingId);
                    Intent decline=new Intent(this,Watch.class).setAction("decline."+incomingId).putExtra("invitation",incomingId);
                    PendingIntent accept=PendingIntent.getActivity(this,13,answer,PendingIntent.FLAG_IMMUTABLE);
                    PendingIntent reject=PendingIntent.getService(this,14,decline,PendingIntent.FLAG_IMMUTABLE);
                    Person who=new Person.Builder().setName("家人").setImportant(true).build();
                    b.setStyle(Notification.CallStyle.forIncomingCall(who,reject,accept))
                     .setOngoing(true).setAutoCancel(false);
                    Notification n=b.build();
                    return n;
                }
                b.addAction(new Notification.Action.Builder(null,"打开接听",open).build());
            }
        }
        return b.build();
    }
    @Override public void onTimeout(int startId,int type){finish("系统已停止后台接收，请重新开启");}
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null||"stop".equals(i.getAction())){finish("已停止接收");return START_NOT_STICKY;}
        if(i.getAction()!=null&&i.getAction().startsWith("decline.")){
            String target=i.getStringExtra("invitation");
            if(current!=this){stopSelf();return START_NOT_STICKY;}
            if(target!=null&&ringing(target)&&!VoiceService.active()){
                incomingId="";dismissIncoming(this);
                pool.execute(()->{
                    try{Net.request(familyLink,"care/decline",new JSONObject().put("call",target));}
                    catch(Exception e){main.post(()->{if(valid())connection("拒接回执未确认，请打开应用查看");});}
                });
            }
            return START_NOT_STICKY;
        }
        if(current==this)return START_NOT_STICKY;
        try{
            status="正在连接，75 分钟后自动停止";
            startForeground(SYNC,message(status,SYNC));
            familyLink=Net.normalize(i.getStringExtra("link"),(LabConfig.FIELD||getPackageName().endsWith(".isolated")));
            feed=new WatchFeed(Net.client(),familyLink);
            manager.cancel(EXPIRED);
            manager.cancel(EVENT);
            dismissIncoming(this);
            wake=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"baijiaan:LiveContact");
            wake.setReferenceCounted(false);
            end=SystemClock.elapsedRealtime()+WatchPlan.WINDOW;
            wake.acquire(WatchPlan.WINDOW);
            current=this;
            stream=new WatchStream(i.getStringExtra("link"), main, new WatchStream.Sink(){
                public void frame(JSONObject care,JSONObject board){
                    if(valid())apply(care,board,true);
                }
                public void denied(){if(valid())finish("邀请失效，接收已停止");}
            });
            stream.start();
            report();
            main.postDelayed(timeout,WatchPlan.WINDOW);
            pool.scheduleWithFixedDelay(this::check,0,2,TimeUnit.SECONDS);
        }catch(RuntimeException e){finish("接收未启动，请核对邀请与系统权限");}
        return START_NOT_STICKY;
    }
    private void report(){
        Notice.prefs(this).edit().putString("window",stats.summary()+latest).apply();
    }
    private void connection(String text){
        status=text;
        if(!showingCall&&!previous.equals(text)){
            manager.notify(SYNC,message(text,SYNC));
            previous=text;
        }
    }
    private void signal(String text,int kind){
        if(kind==INCOMING){
            try{
                startForeground(INCOMING,message(text,kind));
                showingCall=true;
            }catch(IllegalArgumentException|SecurityException notSupported){
                trace("standard-call-fallback");
                manager.notify(kind,message(text,kind,false));
            }
        }else manager.notify(kind,message(text,kind));
        PowerManager power=getSystemService(PowerManager.class);
        trace("posted-"+kind);
        if(kind==INCOMING||kind==EVENT&&plan.priority()>=WatchPlan.HELP)
            attention.start(kind==INCOMING);
        if((LabConfig.FIELD||getPackageName().endsWith(".isolated"))){
            main.postDelayed(()->{
                for(android.service.notification.StatusBarNotification item:manager.getActiveNotifications()){
                    if(item.getId()==kind){trace("listed-"+kind);return;}
                }
                trace("not-listed-"+kind);
            },450);
        }
        latest="\n上次提交通知 "+DateFormat.getTimeInstance().format(new Date())+
                (power.isInteractive()?" · 亮屏":" · 息屏");
        report();
    }
    private void trace(String status){
        if((LabConfig.FIELD||getPackageName().endsWith(".isolated")))
            android.util.Log.i("BJAUsb",status+" "+(getSystemService(PowerManager.class).isInteractive()?"awake":"asleep"));
    }
    private static String note(int priority){
        switch(priority){
            case WatchPlan.URGENT:return "现场仍需帮助，请立即联系";
            case WatchPlan.HELP:return "有求助待核实，请立即联系";
            case WatchPlan.CHECK:return "问安尚未确认，请及时联系";
            case WatchPlan.REPORT:return "协助人已反馈平安，请核实";
            default:return "设备状态异常，请检查连接";
        }
    }
    private boolean valid(){
        if(current!=this)return false;
        if(SystemClock.elapsedRealtime()<end)return true;
        main.post(timeout);
        return false;
    }
    // Only the HTTP work runs on the worker. Stop, UI changes and notification
    // transitions are serialized so a late response cannot reopen an ended call.
    private void check(){
        if(!valid()||stream.fresh())return;
        main.post(()->{if(valid())stats.begin(SystemClock.elapsedRealtime());});
        try{
            JSONObject care=feed.contact();
            if(!valid())return;
            boolean elder=care!=null&&"elder".equals(care.getString("role"));
            JSONObject board=elder?null:feed.board();
            main.post(()->{
                if(valid()&&!stream.fresh())apply(care,board,false);
            });
        }catch(WatchFeed.Denied e){
            main.post(()->{
                if(!valid())return;
                signal("邀请无效或过期，提醒已停止",EXPIRED);
                finish("邀请无效或过期，提醒已停止");
            });
        }catch(Exception e){main.post(()->{if(!stream.fresh())failure();});}
    }
    private void apply(JSONObject care,JSONObject board,boolean pushed){
        try{
            if(pushed){stats.begin(SystemClock.elapsedRealtime());trace("push");}
            if(care!=null){
                int action=plan.call(care.getBoolean("incoming"),care.optString("incoming_id",""),VoiceService.active());
                if(action==WatchPlan.SHOW){
                    incomingId=care.optString("incoming_id","");
                    signal("家人正在呼叫你",INCOMING);
                }else if(action==WatchPlan.CLEAR){incomingId="";dismissIncoming(this);}
            }
            boolean elder=care!=null&&"elder".equals(care.getString("role"));
            if(!elder){
                if(board==null){failure();return;}
                int event=plan.update(WatchFeed.combine(plan,care,board));
                if(event==WatchPlan.SHOW)signal(note(plan.priority()),EVENT);
                else if(event==WatchPlan.CLEAR){attention.clear(false);manager.cancel(EVENT);}
            }
            String text=elder?"等待家人来电":care==null?"仅设备状态 · 语音服务未开启":
                board.getBoolean("online")?"设备在线":"设备离线，可接收来电";
            connection((pushed?"实时连接 · ":"定时查询 · ")+text);
            summary=pushed&&care!=null?new Summary(care,board):null;
            failures=0;
            stats.received(SystemClock.elapsedRealtime());report();
        }catch(org.json.JSONException e){summary=null;failure();}
    }
    private void failure(){
        if(!valid())return;
        if(++failures>=2){
            connection("连接中断，正在重试，请直接联系");
            incomingId="";plan.call(false,"",false);
            dismissIncoming(this);
        }
        report();
    }
    private void finish(String reason){
        status=reason;
        close();
        stopSelf();
    }
    private void close(){
        main.removeCallbacksAndMessages(null);
        if(current==this)current=null;
        attention.stop();
        if(stream!=null)stream.stop();
        if(feed!=null)feed.stop();
        pool.shutdownNow();
        if(wake!=null&&wake.isHeld())wake.release();
        stopForeground(STOP_FOREGROUND_REMOVE);
        showingCall=false;
        manager.cancel(INCOMING);
        manager.cancel(EVENT);
        manager.cancel(SYNC);
    }
    @Override public void onDestroy(){
        if(current==this)status="已停止接收";
        close();
        super.onDestroy();
    }
}
