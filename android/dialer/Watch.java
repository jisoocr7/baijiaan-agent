package cn.baijiaan.dialer;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.os.*;
import java.text.DateFormat;
import java.util.Date;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Explicitly started 30-minute listening window. Never starts a call, microphone or screen. */
public final class Watch extends Service {
    private static final int SYNC=10, EVENT=11, EXPIRED=12, INCOMING=13;
    static volatile String status="未开启接收";
    private static volatile Watch current;
    static boolean active(){return current!=null;}
    static void dismissIncoming(Context c){c.getSystemService(NotificationManager.class).cancel(INCOMING);}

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
    private final Runnable timeout=()->finish("本轮 30 分钟接收已结束");

    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        manager=getSystemService(NotificationManager.class);
        Notice.channels(this);
    }
    private Notification message(String content,int kind){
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
        if(ongoing)b.setOnlyAlertOnce(true).addAction(new Notification.Action.Builder(null,"停止接收",
                PendingIntent.getService(this,1,new Intent(this,Watch.class).setAction("stop"),
                        PendingIntent.FLAG_IMMUTABLE)).build());
        else{
            b.setCategory(call?Notification.CATEGORY_CALL:Notification.CATEGORY_REMINDER)
                .setPublicVersion(new Notification.Builder(this,channel)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("百家安").setContentText(call?"语音来电，解锁后接听":"收到提醒，解锁后查看")
                    .setContentIntent(open).build());
            if(call)b.setTimeoutAfter(45000).addAction(new Notification.Action.Builder(null,"打开接听",open).build());
        }
        return b.build();
    }
    @Override public void onTimeout(int startId,int type){finish("系统已停止后台接收，请重新开启");}
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null||"stop".equals(i.getAction())){finish("已停止接收");return START_NOT_STICKY;}
        if(current==this)return START_NOT_STICKY;
        try{
            status="正在连接，30 分钟后自动停止";
            startForeground(SYNC,message(status,SYNC));
            feed=new WatchFeed(Net.client(),i.getStringExtra("link"));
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
        if(!previous.equals(text)){
            manager.notify(SYNC,message(text,SYNC));
            previous=text;
        }
    }
    private void signal(String text,int kind){
        manager.notify(kind,message(text,kind));
        PowerManager power=getSystemService(PowerManager.class);
        trace("posted-"+kind);
        if(getPackageName().endsWith(".isolated")){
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
        if(getPackageName().endsWith(".isolated"))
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
                if(action==WatchPlan.SHOW)signal("轻触打开百家安，确认后接听",INCOMING);
                else if(action==WatchPlan.CLEAR)dismissIncoming(this);
            }
            boolean elder=care!=null&&"elder".equals(care.getString("role"));
            if(!elder){
                if(board==null){failure();return;}
                int event=plan.update(WatchFeed.combine(plan,care,board));
                if(event==WatchPlan.SHOW)signal(note(plan.priority()),EVENT);
                else if(event==WatchPlan.CLEAR)manager.cancel(EVENT);
            }
            String text=elder?"等待家人来电":care==null?"仅设备状态 · 语音服务未开启":
                board.getBoolean("online")?"设备在线":"设备离线，可接收来电";
            connection((pushed?"实时连接 · ":"定时查询 · ")+text);
            failures=0;
            stats.received(SystemClock.elapsedRealtime());report();
        }catch(org.json.JSONException e){failure();}
    }
    private void failure(){
        if(!valid())return;
        if(++failures>=2){
            connection("连接中断，正在重试，请直接联系");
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
        if(stream!=null)stream.stop();
        if(feed!=null)feed.stop();
        pool.shutdownNow();
        if(wake!=null&&wake.isHeld())wake.release();
        dismissIncoming(this);
        manager.cancel(EVENT);
        stopForeground(STOP_FOREGROUND_REMOVE);
    }
    @Override public void onDestroy(){
        if(current==this)status="已停止接收";
        close();
        super.onDestroy();
    }
}
