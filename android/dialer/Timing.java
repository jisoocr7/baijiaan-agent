package cn.baijiaan.dialer;

import java.util.Locale;

/** Test measurements use elapsedRealtime, except for the OS post time (wall clock). */
final class Timing {
    static final long TARGET = 12000L;
    static long deadline(long start) {return start + TARGET;}
    static boolean accept(long current, long run, long now, boolean handled) {
        return !handled && run >= 0 && run == current && now >= deadline(run) && now-run <= 120000;
    }
    static long sleepGap(long elapsed, long uptime) {
        return Math.max(0,elapsed-uptime);
    }
    static long delay(long start, long now) {
        return Math.max(0, deadline(start) - now);
    }
    static String seconds(long ms) {
        return ms < 0 ? "未记录" : String.format(Locale.ROOT, "%.2f 秒", ms / 1000d);
    }
    static long posted(long wallStart, long wallPost, long wallNow, long sinceStart) {
        // Wall time can jump. Never attribute that jump to Android delivery.
        if (wallPost < wallStart || wallPost > wallNow ||
                Math.abs((wallNow - wallStart) - sinceStart) > 750L) return -1;
        return wallPost - wallStart;
    }
    static String stage(long fired, long sent, long posted) {
        if (fired < 0 || sent < fired || posted < 0) return "缺少时间记录";
        if (fired > TARGET + 1000) return "系统回调延迟";
        if (sent > TARGET + 1000) return "回调后提交延迟";
        if (posted > TARGET + 1000) return "提交后系统发布延迟";
        return "按时发布";
    }
    static String verdict(long sent, long post, boolean listed, boolean interactive, long on) {
        if (sent < 0) return "尚未观察到通知提交";
        if (sent > TARGET + 1000) return "应用提交偏晚，请对照启动和亮屏时间";
        if (!listed) return "已尝试提交，尚未查到本次系统记录";
        if (post < 0) return "系统已收录，时钟变化或时间无效";
        if (post > TARGET + 1000) return "提交接近第 12 秒，系统记录较晚";
        if (interactive) return "提交时手机已可交互，请重新息屏测试";
        if (on < 0) return "约第 12 秒已发布，暂未观察到亮屏";
        if (on > post + 2000) return "约第 12 秒已发布，之后才观察到亮屏";
        return "约第 12 秒已发布，附近有亮屏记录";
    }
}
