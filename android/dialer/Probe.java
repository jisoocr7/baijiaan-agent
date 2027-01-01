package cn.baijiaan.dialer;

import android.app.*;
import android.content.*;
import android.os.*;
import android.service.notification.StatusBarNotification;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** A local, time-limited test. Does not read other apps' notifications. */
public final class Probe extends Service {
    private static final String RUN = "probeRun";
    private static final int STATUS = 150;
    private final Handler main = new Handler(Looper.getMainLooper());
    private NotificationManager manager;
    private PowerManager power;
    private PowerManager.WakeLock cpu;
    private long start, wall, off=-1, on=-1, sent=-1, post=-1, found=-1, service;
    private boolean interactive, locked, registered;
    private String issue = "";
    private boolean finished;

    private long age(){return SystemClock.elapsedRealtime()-start;}
    private static String stamp(long time){
        return new SimpleDateFormat("HH:mm:ss.SSS",Locale.ROOT).format(new Date(time));
    }
    static void startTest(Context c) {
        long begin = SystemClock.elapsedRealtime();
        long wall = System.currentTimeMillis();
        Intent i=new Intent(c,Probe.class).putExtra(RUN,begin).putExtra("wall",wall);
        Notice.prefs(c).edit().putString("probe","点击 "+stamp(wall)+" · 等待服务启动").apply();
        try { c.startForegroundService(i); }
        catch(RuntimeException ex) {
            Notice.prefs(c).edit().putString("probe","未能启动测试 "+ex.getClass().getSimpleName()).apply();
        }
    }
    @Override public IBinder onBind(Intent intent){return null;}

    private final BroadcastReceiver receiver = new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(Intent.ACTION_SCREEN_OFF.equals(i.getAction()) && off<0) off=age();
            if(Intent.ACTION_SCREEN_ON.equals(i.getAction()) && off>=0 && on<0) on=age();
            store();
        }
    };
    private void store(){
        String message = issue.isEmpty()?Timing.verdict(sent, post, found>=0, interactive, on):issue;
        String result="点击 "+stamp(wall)+" · 启动 "+Timing.seconds(service)+
                "\n息屏 "+Timing.seconds(off)+" · 再亮屏 "+Timing.seconds(on)+
                "\n提交 "+Timing.seconds(sent)+(sent<0?"":(interactive?" · 可交互":" · 非交互")+(locked?" · 锁定":" · 未锁定"))+
                "\n系统发布 "+Timing.seconds(post)+" · 查到 "+Timing.seconds(found)+
                "\n"+message;
        Notice.prefs(this).edit().putString("probe",result).apply();
    }
    private void readBack(){
        if(found>=0||sent<0)return;
        try {
            for(StatusBarNotification n:manager.getActiveNotifications()){
                if(n.getId()==Notice.LATER && n.getNotification().extras.getLong(RUN,-1)==start){
                    found=age();
                    post=Timing.posted(wall,n.getPostTime(),System.currentTimeMillis(),found);
                    store();
                    return;
                }
            }
        }catch(RuntimeException e){issue="无法查询本应用通知 "+e.getClass().getSimpleName();store();}
    }
    private void sendTest(){
        if(finished||sent>=0)return;
        if(age()<Timing.TARGET){main.postDelayed(this::sendTest,Timing.TARGET-age());return;}
        try{
            if(!Notice.enabled(this)){issue="通知权限或频道已关闭";store();return;}
            Notification n=new Notification.Builder(this,Notice.ALERT)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("小安提醒 · 本机计时")
                    .setContentText("锁屏测试 · "+stamp(System.currentTimeMillis())+" · 无真实求助")
                    .setCategory(Notification.CATEGORY_REMINDER)
                    .setVisibility(Notification.VISIBILITY_PUBLIC)
                    .setAutoCancel(true).build();
            n.extras.putLong(RUN,start);
            interactive=power.isInteractive();
            locked=getSystemService(KeyguardManager.class).isKeyguardLocked();
            sent=age();
            manager.notify(Notice.LATER,n);
            store();
            for(long wait:new long[]{100,450,1200,3000,6500})main.postDelayed(this::readBack,wait);
        }catch(RuntimeException e){issue="通知异常 "+e.getClass().getSimpleName();store();}
    }
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null||!i.hasExtra(RUN)){stopSelf();return START_NOT_STICKY;}
        main.removeCallbacksAndMessages(null);
        start=i.getLongExtra(RUN,0);
        wall=i.getLongExtra("wall",0);
        service=age();
        off=on=sent=post=found=-1;
        issue="";finished=false;
        manager=getSystemService(NotificationManager.class);
        power=getSystemService(PowerManager.class);
        Notice.channels(this);
        Notification status=new Notification.Builder(this,Notice.SYNC)
            .setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("小安 · 正在计时")
            .setContentText("请息屏，等待 30 秒再查看记录").setOngoing(true).setOnlyAlertOnce(true).build();
        startForeground(STATUS,status);
        if(!registered){
            IntentFilter filter=new IntentFilter(Intent.ACTION_SCREEN_ON);
            filter.addAction(Intent.ACTION_SCREEN_OFF);
            if(Build.VERSION.SDK_INT>=33)registerReceiver(receiver,filter,Context.RECEIVER_NOT_EXPORTED);
            else registerReceiver(receiver,filter);
            registered=true;
        }
        if(cpu!=null&&cpu.isHeld())cpu.release();
        cpu=power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"XiaoAn:TimedTest");
        cpu.acquire(41000L);
        if(!power.isInteractive())off=age();
        manager.cancel(Notice.LATER);
        manager.cancel(Notice.NOW);
        store();
        main.postDelayed(this::sendTest,Timing.delay(start,SystemClock.elapsedRealtime()));
        main.postDelayed(()->{readBack();finished=true;store();stopSelf();},36000L);
        return START_NOT_STICKY;
    }
    @Override public void onTimeout(int startId){stopSelf(startId);}
    @Override public void onTimeout(int startId,int type){stopSelf(startId);}
    @Override public void onDestroy(){
        main.removeCallbacksAndMessages(null);
        if(registered)unregisterReceiver(receiver);
        if(cpu!=null&&cpu.isHeld())cpu.release();
        if(!finished&&sent<0){issue="测试在提交前停止";store();}
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
