package cn.baijiaan.dialer;

public final class TimingTest {
    public static void main(String[] args) {
        // Xiaomi 15: 2.1 did not call notify until +44.58 s; published at +44.59 s.
        assert Timing.verdict(44580,44590,true,true,44640).contains("应用提交偏晚");
        assert Timing.deadline(1000) == 13000;
        assert Timing.accept(1000,1000,13000,false);
        assert Timing.accept(1000,1000,45580,false);
        assert !Timing.accept(1000,1000,13001,true); // duplicate
        assert !Timing.accept(1100,1000,13000,false); // replaced by a new run
        assert !Timing.accept(1000,1000,12000,false); // early
        assert !Timing.accept(1000,1000,121001,false); // expired
        assert Timing.sleepGap(44580,12000) == 32580;
        assert Timing.sleepGap(12000,12001) == 0;
        assert Timing.delay(1200, 1500) == 11700;
        assert Timing.delay(1200, 30000) == 0;
        assert Timing.posted(7000, 19026, 21000, 14000) == 12026;
        assert Timing.posted(7000, 19026, 25000, 14000) == -1;
        assert Timing.posted(7000, 6900, 21000, 14000) == -1;
        assert Timing.verdict(-1,-1,false,false,-1).contains("尚未观察");
        assert Timing.verdict(12005,-1,false,false,-1).contains("尚未查到");
        assert Timing.verdict(12005,-1,true,false,-1).contains("时间无效");
        assert Timing.verdict(12005,12020,true,false,-1).contains("暂未观察");
        assert Timing.verdict(12005,12020,true,false,25550).contains("之后才");
        assert Timing.verdict(12005,12020,true,false,12600).contains("附近有亮屏");
        assert Timing.verdict(12005,12020,true,true,10500).contains("已可交互");
        assert Timing.verdict(12005,24500,true,false,25550).contains("系统记录较晚");
        assert Timing.verdict(25005,25020,true,true,24990).contains("应用提交偏晚");
        assert Timing.seconds(12005).equals("12.01 秒");
        WatchStats stats=new WatchStats();
        stats.begin(1000);stats.received(1100);
        stats.begin(6100); // failed connection
        stats.begin(47100);stats.received(47300);
        assert stats.summary().contains("3 次，成功 2 次");
        assert stats.summary().contains("41.00 秒");
        assert stats.summary().contains("46.20 秒");
        System.out.println("PASS Xiaomi 44.58 s, deadlines, sleep, duplicate/stale alarms, clock change, wake ordering and network gaps");
    }
}
