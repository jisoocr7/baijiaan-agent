package cn.baijiaan.dialer;

import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.AudioManager;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;

/** User-initiated family call. Session and invitation never survive process death. */
public final class VoiceService extends Service {
    private static final String CHANNEL = "baijiaan_voice_active";
    private static final int NOTICE = 431;
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static volatile Call current;
    static volatile String status = "";
    private Call owned;

    static boolean active() { return current != null; }
    static boolean live() { Call call = current; return call != null && call.audio != null && call.peer.live(); }
    static boolean muted() { Call call = current; return call != null && call.peer.muted(); }
    static boolean speaker() {
        Call call = current;
        try { return call != null && call.audio != null && call.audio.speaker(); }
        catch (RuntimeException e) { return false; }
    }

    // All UI and service commands run on the main thread. The tag also guards stale notification actions.
    static void start(Activity activity, String link, String answer) {
        if (active()) return;
        if (!VoicePeer.valid(link)) { status = "请使用有效家庭邀请"; return; }
        if (activity.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            status = "请先允许使用麦克风"; return;
        }
        Call call = current = new Call(link,answer);
        status = "正在建立语音连接";
        try {
            activity.startForegroundService(new Intent(activity, VoiceService.class)
                    .putExtra("tag", call.tag));
            MAIN.postDelayed(() -> {
                if (call == current && call.owner == null) call.stop("语音服务启动超时");
            }, 8000);
        } catch (RuntimeException e) {
            call.stop("无法启动语音，请在前台检查权限后重试");
        }
    }

    static void hangup(Context context) {
        Call call = current;
        if (call != null) call.stop("已挂断");
    }

    static void toggleMute() {
        Call call = current;
        if (call == null || !live()) return;
        call.peer.toggleMute();
        call.update();
    }

    static void toggleSpeaker() {
        Call call = current;
        if (call == null || !live()) return;
        try { if (call.audio.toggleSpeaker()) { call.update(); return; } }
        catch (RuntimeException ignored) {}
        status = "暂时无法切换播放设备";
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        Call call = current;
        if (call == null) { stopSelf(startId); return START_NOT_STICKY; }
        if (intent == null || call.tag != intent.getLongExtra("tag", -1)) return START_NOT_STICKY;
        if ("hangup".equals(intent.getAction())) call.stop("已挂断");
        else if (call.owner == null) {
            owned = call;
            call.begin(this);
        }
        return START_NOT_STICKY;
    }

    @Override public void onDestroy() {
        if (owned != null && owned == current) owned.stop("语音已结束");
        super.onDestroy();
    }

    private static final class Call implements VoicePeer.Listener {
        final long tag = SystemClock.elapsedRealtimeNanos();
        final VoicePeer peer = new VoicePeer(this);
        private final Runnable pulse = this::check;
        private String link;
        private VoiceService owner;
        private VoiceAudio audio;
        private PowerManager.WakeLock awake;
        private long started;

        final String answer;
        Call(String link, String answer) { this.link = link; this.answer=answer; }

        Notification notification() {
            int immutable = PendingIntent.FLAG_IMMUTABLE;
            Intent open = new Intent(owner, Home.class)
                    .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            PendingIntent end = PendingIntent.getService(owner, (int) tag,
                    new Intent(owner, VoiceService.class).setAction("hangup").putExtra("tag", tag),
                    immutable | PendingIntent.FLAG_UPDATE_CURRENT);
            return new Notification.Builder(owner, CHANNEL)
                    .setSmallIcon(android.R.drawable.sym_action_call)
                    .setCategory(Notification.CATEGORY_CALL)
                    .setContentTitle("百家安 · 家庭语音").setContentText(status)
                    .setContentIntent(PendingIntent.getActivity(owner, NOTICE, open, immutable))
                    .setVisibility(Notification.VISIBILITY_PRIVATE)
                    .setOngoing(true).setOnlyAlertOnce(true)
                    .addAction(new Notification.Action.Builder(null, "挂断", end).build())
                    .build();
        }

        void begin(VoiceService service) {
            owner = service;
            try {
                NotificationManager manager = owner.getSystemService(NotificationManager.class);
                manager.createNotificationChannel(new NotificationChannel(CHANNEL, "语音通话中",
                        NotificationManager.IMPORTANCE_LOW));
                owner.startForeground(NOTICE, notification());
                started = SystemClock.elapsedRealtime();
                awake = owner.getSystemService(PowerManager.class)
                        .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "baijiaan:voice");
                awake.acquire(305000);
                peer.open(Net.client(), link,answer);
                MAIN.postDelayed(pulse, 1000);
            } catch (RuntimeException e) {
                stop("语音未启动，请检查网络和麦克风权限");
            } finally { link = null; }
        }

        void check() {
            if (this != current) return;
            long elapsed = SystemClock.elapsedRealtime() - started;
            if (elapsed >= 300000) { stop("本次通话已达 5 分钟"); return; }
            if (audio == null && elapsed >= 45000) { stop("无人接听，请改用电话"); return; }
            if (owner.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                stop("麦克风权限已关闭"); return;
            }
            peer.heartbeat();
            MAIN.postDelayed(pulse, 1000);
        }

        void update() {
            status = audio == null ? "正在呼叫，等待对方接听" :
                    (peer.muted() ? "语音已接通 · 已静音" : "语音已接通");
            try { owner.getSystemService(NotificationManager.class).notify(NOTICE, notification()); }
            catch (RuntimeException ignored) {}
        }

        @Override public void waiting() { MAIN.post(() -> { if (this == current) update(); }); }

        @Override public void connected() {
            MAIN.post(() -> {
                if (this != current || !peer.live()) return;
                try {
                    audio = new VoiceAudio(owner.getSystemService(AudioManager.class), peer, this::finished);
                    audio.start();
                    update();
                } catch (RuntimeException e) {
                    stop("无法开启语音，请检查音频设备或其他通话");
                }
            });
        }

        @Override public void finished(String reason) { MAIN.post(() -> stop(reason)); }

        void stop(String reason) {
            if (this != current) return;
            current = null;
            status = reason;
            link = null;
            MAIN.removeCallbacks(pulse);
            peer.close();
            try { if (audio != null) audio.stop(); }
            catch (RuntimeException ignored) {}
            try { if (awake != null && awake.isHeld()) awake.release(); }
            catch (RuntimeException ignored) {}
            if (owner != null) {
                owner.owned = null;
                owner.stopForeground(STOP_FOREGROUND_REMOVE);
                owner.stopSelf();
            }
        }
    }
}
