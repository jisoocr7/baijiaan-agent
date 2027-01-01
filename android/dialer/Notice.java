package cn.baijiaan.dialer;

import android.app.*;
import android.content.Context;
import android.content.SharedPreferences;
import android.media.*;
import android.provider.Settings;
import android.service.notification.StatusBarNotification;
import java.text.DateFormat;
import java.util.Date;

final class Notice {
    static final String ALERT="baijiaan_help";
    static final String CALL="baijiaan_incoming";
    static final String SYNC="baijiaan_status";
    static final int NOW=141, LATER=142;
    static void channels(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        NotificationChannel ch=new NotificationChannel(ALERT,"问安与求助",NotificationManager.IMPORTANCE_HIGH);
        ch.setSound(Settings.System.DEFAULT_NOTIFICATION_URI,new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_NOTIFICATION).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
        ch.enableVibration(true);
        ch.setVibrationPattern(new long[]{0,400,200,400});
        ch.setLockscreenVisibility(Notification.VISIBILITY_PRIVATE);
        m.createNotificationChannel(ch);
        NotificationChannel call=new NotificationChannel(CALL,"家庭语音来电",NotificationManager.IMPORTANCE_HIGH);
        call.setSound(Settings.System.DEFAULT_RINGTONE_URI,new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
        call.enableVibration(true);
        call.setVibrationPattern(new long[]{0,350,150,350});
        call.setLockscreenVisibility(Notification.VISIBILITY_PRIVATE);
        m.createNotificationChannel(call);
        m.createNotificationChannel(new NotificationChannel(SYNC,"家庭连接",NotificationManager.IMPORTANCE_LOW));
    }
    static SharedPreferences prefs(Context c){return c.getSharedPreferences("diag",Context.MODE_PRIVATE);}
    static void record(Context c,String info){
        String stamp=DateFormat.getTimeInstance().format(new Date());
        prefs(c).edit().putString("last",stamp+"  "+info).apply();
    }
    static boolean enabled(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        NotificationChannel ch=m.getNotificationChannel(ALERT);
        return m.areNotificationsEnabled() && ch!=null && ch.getImportance()>0;
    }
    static String report(Context c){
        return settings(c)+"\n"+prefs(c).getString("last","即时测试尚未执行");
    }
    static String settings(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        NotificationChannel ch=m.getNotificationChannel(ALERT);
        AudioManager a=c.getSystemService(AudioManager.class);
        NotificationChannel call=m.getNotificationChannel(CALL);
        String perm=m.areNotificationsEnabled()?"允许":"关闭";
        String level=ch==null?"未建立":ch.getImportance()==0?"已禁用":ch.getImportance()<3?"静默":ch.getImportance()>=4?"高":"普通";
        String sound=ch==null||ch.getSound()==null?"无":"已设置";
        String mode=a.getRingerMode()==AudioManager.RINGER_MODE_NORMAL?"正常":"静音或振动";
        return "通知权限 "+perm+"　求助频道 "+level+"\n铃声 "+sound+"　通知音量 "+a.getStreamVolume(AudioManager.STREAM_NOTIFICATION)+
              "\n系统 "+mode+"　勿扰 "+(m.getCurrentInterruptionFilter()==NotificationManager.INTERRUPTION_FILTER_ALL?"关":"请检查")+
              "\n频道振动 "+(ch!=null&&ch.shouldVibrate()?"开":"关")+
            "\n来电频道 "+(call==null||call.getImportance()==0?"关闭":
                    call.getImportance()<3||call.getSound()==null?"静默":"已开启");
    }
    static void test(Context c,int id){
        try{
            NotificationManager m=c.getSystemService(NotificationManager.class);
            boolean locked=c.getSystemService(KeyguardManager.class).isKeyguardLocked();
            if(!enabled(c)){record(c,"系统通知或求助频道未开启");return;}
            m.cancel(id);
            Notification msg=new Notification.Builder(c,ALERT)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle("小安提醒 · 本机测试")
                .setContentText("即时通知测试，无真实求助")
                .setCategory(Notification.CATEGORY_REMINDER)
                .setVisibility(Notification.VISIBILITY_PUBLIC)
                .setAutoCancel(true).build();
            m.notify(id,msg);
            String stage=locked?"锁屏":"亮屏";
            record(c,stage+" · 已调用系统通知");
            new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(()->{
                try{
                    for(StatusBarNotification n:m.getActiveNotifications()){
                        if(n.getId()==id){
                            record(c,stage+" · 系统通知栏已有测试通知");
                            return;
                        }
                    }
                    record(c,stage+" · 系统未保留通知或已被清除");
                }catch(RuntimeException e){record(c,"无法读取本应用通知状态");}
            },900);
        }catch(RuntimeException e){record(c,"通知失败 "+e.getClass().getSimpleName());}
    }
}
