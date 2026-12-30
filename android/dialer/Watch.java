package cn.baijiaan.dialer;

import android.app.*;
import android.content.Intent;
import android.os.*;
import java.io.*;
import java.net.URL;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

/** Explicitly started, short live drill. No background auto-start, recordings or contact list. */
public final class Watch extends Service {
    static final String ALERT=Notice.ALERT, SYNC=Notice.SYNC;
    private PowerManager.WakeLock lock;
    private final ScheduledExecutorService pool=Executors.newSingleThreadScheduledExecutor();
    private NotificationManager manager;
    private long end;
    private volatile boolean running;
    private String last="";
    private int failures=0;

    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        manager=getSystemService(NotificationManager.class);
        Notice.channels(this);
    }
    private Notification message(String content,boolean alert){
        Intent back=new Intent(this,Dialer.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP);
        Notification.Builder b=new Notification.Builder(this,alert?ALERT:SYNC)
          .setSmallIcon(android.R.drawable.ic_dialog_info)
          .setContentTitle("百家安 · "+(alert?"家庭提醒":"联调中")).setContentText(content)
          .setVisibility(Notification.VISIBILITY_PRIVATE)
          .setOngoing(!alert).setAutoCancel(alert)
          .setContentIntent(PendingIntent.getActivity(this,0,back,PendingIntent.FLAG_IMMUTABLE));
        if(!alert)b.addAction(new Notification.Action.Builder(null,"停止",
           PendingIntent.getService(this,1,new Intent(this,Watch.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE)).build());
        return b.build();
    }
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null||"stop".equals(i.getAction())){stopSelf();return START_NOT_STICKY;}
        if(running)return START_NOT_STICKY;
        running=true;

        final String link=i.getStringExtra("link");
        startForeground(10,message(link==null?"请锁屏，12 秒后发送测试通知":"正在连接，30 分钟后自动停止",false));
        if(link==null){
            lock=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"XiaoAn:Test");
            lock.acquire(18000L);
            Notice.record(this,"锁屏测试已启动，12 秒后发送");
            pool.schedule(()->{
                if(running){
                    Notice.test(this,Notice.LATER);
                    new Handler(Looper.getMainLooper()).postDelayed(()->stopSelf(id),2000);
                }
            },12,TimeUnit.SECONDS);
        }else{
            end=SystemClock.elapsedRealtime()+1800000;
            pool.scheduleWithFixedDelay(()->check(link),0,5,TimeUnit.SECONDS);
        }
        return START_NOT_STICKY;
    }
    private void check(String link){
        if(!running||SystemClock.elapsedRealtime()>end){stopSelf();return;}
        try {
            String[] parts=link.split("#");
            HttpsURLConnection c=(HttpsURLConnection)new URL(parts[0]+"state").openConnection();
            c.setInstanceFollowRedirects(false);c.setConnectTimeout(4000);c.setReadTimeout(4000);
            c.setRequestProperty("Authorization","Bearer "+parts[1]);
            c.setUseCaches(false);
            try{
                int code=c.getResponseCode();
                if(code==401||code==403){
                    manager.notify(12,message("邀请无效或过期，提醒已停止",true));
                    stopSelf();return;
                }
                if(code!=200)throw new IOException();
                try(BufferedReader in=new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))){
                    JSONObject d=new JSONObject(in.readLine());
                    if(!running)return;
                    int s=d.getInt("s");
                    String key=d.optLong("id",0)+"/"+s;
                    String msg=d.optBoolean("online")?"设备在线 · 等待新消息":"设备离线 · 请检查连接";
                    if(!key.equals(last)||failures!=0)manager.notify(10,message(msg,false));
                    failures=0;
                    if(!key.equals(last)&&(s==4||s==5||s==6)&&d.optInt("got",0)==0){
                        String note=s==4?"收到求助，请立即核实":s==5?"问安尚未确认，请及时联系":"请检查设备";
                        if(!d.optBoolean("online"))note="上次状态 · "+note;
                        manager.notify(11,message(note,true));
                    }
                    last=key;
                }
            }finally{c.disconnect();}
        }catch(Exception ex){
            if(running&&++failures==3)manager.notify(10,message("连接中断，正在重试，请直接联系",false));
        }
    }
    @Override public void onDestroy(){
        if(lock!=null&&lock.isHeld())lock.release();
        running=false;pool.shutdownNow();stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();
    }
}
