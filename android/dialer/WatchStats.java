package cn.baijiaan.dialer;

/** Session-local monotonic timing. No identifiers, invitations, content or call data. */
final class WatchStats {
    private long previous=-1, previousSuccess=-1, longest=-1, longestSuccess=-1;
    private int attempts, successes;
    void begin(long now) {
        if(previous>=0)longest=Math.max(longest,now-previous);
        previous=now;
        attempts++;
    }
    void received(long now) {
        if(previousSuccess>=0)longestSuccess=Math.max(longestSuccess,now-previousSuccess);
        previousSuccess=now;
        successes++;
    }
    String summary() {
        return "本轮查询 "+attempts+" 次，成功 "+successes+" 次"+
            "\n最长查询间隔 "+Timing.seconds(longest)+
            "\n两次成功间隔最长 "+Timing.seconds(longestSuccess);
    }
}
