package cn.baijiaan.dialer;

import android.app.*;
import android.content.*;
import android.os.*;
import android.service.notification.StatusBarNotification;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** One user-requested local timer. The OS can deliver it after process recreation. */
public final class Probe extends BroadcastReceiver {
    private static final String RUN="probeRun";
    private static final String ACTION="cn.baijiaan.dialer.lab.TEST_DEADLINE";
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    private static BroadcastReceiver screen;

    private static SharedPreferences prefs(Context c){
        return c.getSharedPreferences("alarm22",Context.MODE_PRIVATE);
    }
    private static String stamp(long time){
        return new SimpleDateFormat("HH:mm:ss.SSS",Locale.ROOT).format(new Date(time));
    }
    static boolean allowed(Context c){
        return Build.VERSION.SDK_INT<31 || c.getSystemService(AlarmManager.class).canScheduleExactAlarms();
    }
    private static void stopTracking(Context c){
        if(screen!=null){c.unregisterReceiver(screen);screen=null;}
    }
    private static void track(Context c,long run){
        stopTracking(c);
        screen=new BroadcastReceiver(){
            @Override public void onReceive(Context context,Intent i){
                SharedPreferences p=prefs(context);
                if(p.getLong(RUN,-1)!=run)return;
                long age=SystemClock.elapsedRealtime()-run;
                if(age>60000){stopTracking(c);return;}
                if(Intent.ACTION_SCREEN_OFF.equals(i.getAction())&&!p.contains("off"))
                    p.edit().putLong("off",age).apply();
                if(Intent.ACTION_SCREEN_ON.equals(i.getAction())&&p.contains("off")&&!p.contains("on"))
                    p.edit().putLong("on",age).apply();
            }
        };
        IntentFilter f=new IntentFilter(Intent.ACTION_SCREEN_ON);
        f.addAction(Intent.ACTION_SCREEN_OFF);
        if(Build.VERSION.SDK_INT>=33)c.registerReceiver(screen,f,Context.RECEIVER_NOT_EXPORTED);
        else c.registerReceiver(screen,f);
        // Cleanup only. This handler never triggers a notification.
        MAIN.postDelayed(()->{if(prefs(c).getLong(RUN,-1)==run)stopTracking(c);},60000);
    }
    static String startTest(Context ctx){
        Context c=ctx.getApplicationContext();
        long run=SystemClock.elapsedRealtime();
        SharedPreferences p=prefs(c);
        long prior=p.getLong(RUN,-1);
        if(prior>=0 && run>=prior && run-prior<30000 && !p.contains("error"))
            return "本轮仍在观察，请勿重复计时";
        if(!allowed(c))return "尚未获得闹钟和提醒权限";
        if(!p.edit().clear().putLong(RUN,run).putLong("wall",System.currentTimeMillis())
                .putLong("up",SystemClock.uptimeMillis()).commit())return "计时记录未保存，请稍后重试";
        try{
            Intent i=new Intent(c,Probe.class).setAction(ACTION).putExtra(RUN,run);
            PendingIntent target=PendingIntent.getBroadcast(c,Notice.LATER,i,
                    PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_CANCEL_CURRENT);
            NotificationManager manager=c.getSystemService(NotificationManager.class);
            manager.cancel(Notice.LATER);
            manager.cancel(Notice.NOW);
            track(c,run);
            c.getSystemService(AlarmManager.class).setExactAndAllowWhileIdle(
                    AlarmManager.ELAPSED_REALTIME_WAKEUP,Timing.deadline(run),target);
            p.edit().putLong("armed",SystemClock.elapsedRealtime()-run).apply();
            return "计时已启动，请立即锁屏";
        }catch(RuntimeException ex){
            String reason="系统未接受计时 · "+ex.getClass().getSimpleName();
            p.edit().putString("error",reason).apply();
            return reason;
        }
    }

    @Override public void onReceive(Context ctx,Intent i){
        if(i==null||!ACTION.equals(i.getAction()))return;
        Context c=ctx.getApplicationContext();
        SharedPreferences p=prefs(c);
        long run=i.getLongExtra(RUN,-1), now=SystemClock.elapsedRealtime();
        if(!Timing.accept(p.getLong(RUN,-1),run,now,p.contains("fired")))return;
        long elapsed=now-run, uptime=SystemClock.uptimeMillis()-p.getLong("up",0);
        p.edit().putLong("fired",elapsed).putLong("sleep",Timing.sleepGap(elapsed,uptime)).apply();
        try{
            if(!Notice.enabled(c)){p.edit().putString("error","通知权限或频道已关闭").apply();return;}
            Notification n=new Notification.Builder(c,Notice.ALERT)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("小安提醒 · 本机计时")
                    .setContentText("锁屏测试 · "+stamp(System.currentTimeMillis())+" · 无真实求助")
                    .setCategory(Notification.CATEGORY_REMINDER)
                    .setVisibility(Notification.VISIBILITY_PUBLIC)
                    .setAutoCancel(true).build();
            n.extras.putLong(RUN,run);
            boolean interactive=c.getSystemService(PowerManager.class).isInteractive();
            boolean locked=c.getSystemService(KeyguardManager.class).isKeyguardLocked();
            long sent=SystemClock.elapsedRealtime()-run;
            c.getSystemService(NotificationManager.class).notify(Notice.LATER,n);
            p.edit().putLong("sent",sent).putBoolean("interactive",interactive)
                    .putBoolean("locked",locked).apply();
        }catch(RuntimeException ex){
            p.edit().putString("error","提交失败 · "+ex.getClass().getSimpleName()).apply();
            return;
        }
        PendingResult pending=goAsync();
        MAIN.postDelayed(()->{
            try {readBack(c,run);} finally {pending.finish();}
        },350);
    }

    private static void readBack(Context c,long run){
        SharedPreferences p=prefs(c);
        if(run!=p.getLong(RUN,-1)||!p.contains("sent")||p.contains("found"))return;
        try{
            for(StatusBarNotification n:c.getSystemService(NotificationManager.class).getActiveNotifications()){
                if(n.getId()==Notice.LATER && n.getNotification().extras.getLong(RUN,-1)==run){
                    long found=SystemClock.elapsedRealtime()-run;
                    long post=Timing.posted(p.getLong("wall",0),n.getPostTime(),System.currentTimeMillis(),found);
                    p.edit().putLong("found",found).putLong("post",post).apply();
                    return;
                }
            }
        }catch(RuntimeException ex){
            p.edit().putString("error","通知查询失败 · "+ex.getClass().getSimpleName()).apply();
        }
    }

    private static String seconds(SharedPreferences p,String key){
        return Timing.seconds(p.getLong(key,-1));
    }
    static String result(Context c){
        SharedPreferences p=prefs(c);
        long run=p.getLong(RUN,-1);
        if(run<0)return "等待首次系统计时";
        readBack(c,run);
        boolean interactive=p.getBoolean("interactive",false);
        long sent=p.getLong("sent",-1), age=SystemClock.elapsedRealtime()-run;
        String message=Timing.verdict(sent,p.getLong("post",-1),p.contains("found"),interactive,p.getLong("on",-1));
        if(sent>Timing.TARGET+1000 && p.getLong("post",-1)>=0)
            message=Timing.stage(p.getLong("fired",-1),sent,p.getLong("post",-1));
        if(!p.contains("fired"))message=age<0||age>120000?"本次计时已过期，未收到回调":
            (age<Timing.TARGET?"等待系统唤醒":"已到期，尚未收到系统回调");
        return "2.2 · 点击 "+stamp(p.getLong("wall",0))+" · 登记 "+seconds(p,"armed")+
                "\n息屏 "+seconds(p,"off")+" · 再亮屏 "+seconds(p,"on")+
                "\n系统回调 "+seconds(p,"fired")+" · 休眠约 "+seconds(p,"sleep")+
                "\n提交 "+seconds(p,"sent")+(sent<0?"":(interactive?" · 可交互":" · 非交互")+
                (p.getBoolean("locked",false)?" · 锁定":" · 未锁定"))+
                "\n系统发布 "+seconds(p,"post")+" · 查到 "+seconds(p,"found")+
                "\n"+p.getString("error",message);
    }
}
