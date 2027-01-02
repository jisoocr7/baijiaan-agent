package cn.baijiaan.dialer;

import android.app.*;
import android.content.Context;
import android.media.*;
import android.os.*;
import android.util.Log;

/** Only runs during explicitly enabled live reception. No alarm stream, volume or policy changes. */
final class Attention {
    private final Context ctx;
    private final NotificationManager notifications;
    private final AudioManager audio;
    private final Vibrator vibrator;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private MediaPlayer player;
    private boolean call,active,vibrating;
    private long expiry;
    private int generation;
    private String channel;
    private AudioAttributes attributes;

    Attention(Context c){
        ctx=c;notifications=c.getSystemService(NotificationManager.class);
        audio=c.getSystemService(AudioManager.class);vibrator=c.getSystemService(Vibrator.class);
    }
    private void mark(String event){
        if((LabConfig.FIELD||ctx.getPackageName().endsWith(".isolated")))
            Log.i("BJAUsb",(call?"call-":"sos-")+event+" "+
                (ctx.getSystemService(PowerManager.class).isInteractive()?"awake":"asleep"));
    }
    private int policy(){
        NotificationChannel n=notifications.getNotificationChannel(channel);
        if(n==null)return 0;
        int stream=call?AudioManager.STREAM_RING:AudioManager.STREAM_NOTIFICATION;
        return AlertPolicy.allow(notifications.areNotificationsEnabled()&&n.getImportance()>=NotificationManager.IMPORTANCE_DEFAULT,
            notifications.getCurrentInterruptionFilter()==NotificationManager.INTERRUPTION_FILTER_ALL,
            VoiceService.active()||audio.getMode()!=AudioManager.MODE_NORMAL,
            audio.getRingerMode(),n.getSound()!=null,audio.getStreamVolume(stream)>0&&!audio.isStreamMute(stream),
            n.shouldVibrate()&&vibrator!=null&&vibrator.hasVibrator());
    }
    void start(boolean incoming){
        if(!AlertPolicy.replace(active&&call,incoming))return;
        stop();call=incoming;channel=call?Notice.CALL:Notice.ALERT;
        try{
            int p=policy();
            if(p==0){mark("policy-silent");return;}
            active=true;expiry=SystemClock.elapsedRealtime()+(call?45000:5000);
            attributes=new AudioAttributes.Builder().setUsage(call?AudioAttributes.USAGE_NOTIFICATION_RINGTONE:
                AudioAttributes.USAGE_NOTIFICATION).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
            if((p&AlertPolicy.VIBRATE)!=0){
                try{
                    long[] pattern=call?new long[]{0,500,170,500,1050}:new long[]{0,440,180,440,450,440};
                    vibrator.vibrate(VibrationEffect.createWaveform(pattern,call?0:-1),attributes);
                    vibrating=true;mark("vibration-request");
                }catch(RuntimeException e){mark("vibration-failed");}
            }
            ui.postDelayed(this::monitor,300);
            if((p&AlertPolicy.SOUND)==0)return;
            final int ticket=generation;
            MediaPlayer mp=player=new MediaPlayer();
            mp.setAudioAttributes(attributes);
            mp.setOnErrorListener((v,a,b)->{if(ticket==generation){mark("playback-error");release();}return true;});
            mp.setOnCompletionListener(v->{if(ticket==generation)release();});
            mp.setOnPreparedListener(v->{
                if(ticket!=generation||v!=player)return;
                try{
                    if((policy()&AlertPolicy.SOUND)==0||SystemClock.elapsedRealtime()>=expiry){release();return;}
                    v.setLooping(call);v.start();
                    mark(v.isPlaying()?"playing":"not-playing");
                    ui.postDelayed(()->{
                        if(ticket==generation&&player==v){
                            try{mark("position-ms-"+v.getCurrentPosition());}catch(RuntimeException ignored){}
                        }
                    },400);
                }catch(RuntimeException e){mark("play-failed");release();}
            });
            mp.setDataSource(ctx,notifications.getNotificationChannel(channel).getSound());
            mp.prepareAsync();
        }catch(Exception e){mark("unavailable");release();}
    }
    private void monitor(){
        if(!active)return;
        try{
            int p=policy();
            if(SystemClock.elapsedRealtime()>=expiry||p==0){stop();return;}
            if((p&AlertPolicy.SOUND)==0)release();
            if((p&AlertPolicy.VIBRATE)==0)stopVibration();
            ui.postDelayed(this::monitor,300);
        }catch(RuntimeException e){stop();}
    }
    boolean active(){return active;}
    void clear(boolean incoming){if(active&&call==incoming)stop();}
    private void release(){
        if(player!=null){try{player.release();}catch(RuntimeException ignored){}player=null;}
    }
    private void stopVibration(){
        if(vibrating){try{vibrator.cancel();}catch(RuntimeException ignored){}vibrating=false;}
    }
    void stop(){
        generation++;ui.removeCallbacksAndMessages(null);
        if(active)mark("stop");
        active=false;release();stopVibration();
    }
}
