package cn.baijiaan.dialer;

public final class TimingTest {
    public static void main(String[] args) {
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
        System.out.println("PASS timing, sleep, delayed posting, invalid clocks, wake ordering");
    }
}
