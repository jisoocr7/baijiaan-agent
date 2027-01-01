package cn.baijiaan.dialer;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.URL;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

/** One foreground, one trusted local number, one bounded authorization. */
public final class Dialer extends Activity {
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private EditText number, invite, family;
    private TextView status, diagnostics, timing, monitor;
    private int pending=-1;
    private boolean openedAlarmSettings;
    private final Runnable refresh=new Runnable(){
        public void run(){
            diagnostics.setText(Notice.report(Dialer.this));
            timing.setText(Probe.result(Dialer.this));
            monitor.setText(Notice.prefs(Dialer.this).getString("window","暂无查询记录"));
            main.postDelayed(this,1000);
        }
    };
    private int generation;
    private long until;

    private TextView text(LinearLayout view, String label, int size) {
        TextView v = new TextView(this);
        v.setText(label); v.setTextSize(size); v.setTextColor(Color.rgb(38,49,76));
        v.setPadding(0,24,0,16); view.addView(v); return v;
    }
    private void button(LinearLayout view, String label, View.OnClickListener act) {
        Button b = new Button(this); b.setText(label); b.setOnClickListener(act);
        view.addView(b);
    }
    @Override public void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView pane = new ScrollView(this);
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL); v.setPadding(50,120,50,120);
        pane.addView(v); setContentView(pane);
        Notice.channels(this);
        text(v,"小安提醒 · 2.2",26);
        status=text(v,"请选择联调方式",17);
        button(v,"12 秒后测试锁屏通知",x->watch(1));
        text(v,"首次如需授权，请允许“闹钟和提醒”，返回后再点测试。看到“计时已启动”再锁屏，30 秒内不要碰手机。",15);
        timing=text(v,"等待首次计时",16);
        timing.setBackgroundColor(Color.rgb(239,244,251));
        timing.setPadding(20,18,20,18);
        button(v,"复制计时结果",x->{
            String data=Probe.result(this);
            android.content.ClipboardManager clipboard=getSystemService(android.content.ClipboardManager.class);
            clipboard.setPrimaryClip(android.content.ClipData.newPlainText("小安计时",data+"\n"+Notice.settings(this)));
            status.setText("已复制计时和通知设置，不含邀请或号码");
        });
        text(v,"通知设置",20);
        diagnostics=text(v,"正在检查",16);
        button(v,"立即测试通知",x->watch(0));
        button(v,"打开问安与求助通知设置",x->{
            try{
                startActivity(new Intent(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                    .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName())
                    .putExtra(android.provider.Settings.EXTRA_CHANNEL_ID,Notice.ALERT));
            }catch(RuntimeException e){
                startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));
            }
        });
        button(v,"打开应用通知总开关",x->startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
              .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName())));
        text(v,"家属手机 · 只需网络",15);
        monitor=text(v,"暂无查询记录",15);
        family=new EditText(this);family.setInputType(129);family.setHint("家属专属链接");v.addView(family);
        button(v,"开始接收提醒 · 30 分钟",x->watch(2));
        button(v,"打开家属网页", x->{
            String link=familyLink();
            if(link!=null)startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(link)));
        });
        button(v,"停止接收提醒",x->{stopService(new Intent(this,Watch.class));status.setText("已停止接收提醒");});
        text(v,"备用手机 · SIM 电话",20);
        text(v,"请使用有通话能力的 SIM 卡。仅拨打下方已同意测试的中国大陆手机号码，按手机套餐计费。对方接听后使用本机麦克风和听筒。",16);
        number = new EditText(this); number.setInputType(3);
        number.setHint("接听方手机号"); v.addView(number);
        button(v,"先打开拨号盘试拨", x -> {
            String n = localNumber();
            if (n!=null) dial(n,false);
        });
        button(v,"本机自动试拨 · 需确认",x->trial());
        invite = new EditText(this); invite.setInputType(129);
        invite.setHint("设备专属邀请链接"); v.addView(invite);
        text(v,"自动拨号只在本页前台生效。问安无明确答复且超过等待时间后，自动拨出一次。请先选择默认通话卡。退出或锁屏即停止。",15);
        button(v,"授权一次自动拨号 · 15 分钟", x -> arm());
        button(v,"停止等待", x -> stop("已停止"));

    }
    private String familyLink(){
        String link=family.getText().toString().trim();
        if(link.matches("https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/link18/(care/)?#[0-9a-f]{48}"))return link;
        status.setText("请检查家属邀请链接"); return null;
    }
    @Override protected void onResume(){
        super.onResume();main.removeCallbacks(refresh);main.post(refresh);
        if(openedAlarmSettings){
            openedAlarmSettings=false;
            status.setText(Probe.allowed(this)?"已获授权，请再点一次计时":"闹钟和提醒未授权，尚未计时");
        }
        if(pending>=0&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)==PackageManager.PERMISSION_GRANTED){
            int task=pending;pending=-1;main.post(()->watch(task));
        }
    }
    @Override public void onRequestPermissionsResult(int code,String[] perms,int[] grants){
        super.onRequestPermissionsResult(code,perms,grants);
        if(code!=2)return;
        int task=pending;pending=-1;
        if(grants.length==0||grants[0]!=PackageManager.PERMISSION_GRANTED){
            Notice.record(this,"通知权限未获允许，请打开总开关");
            status.setText("请允许通知后重试");return;
        }
        if(task>=0)main.postDelayed(()->watch(task),350);
    }
    private void watch(int task){
        boolean test=task==1;
        if (Build.VERSION.SDK_INT>=33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){
            pending=task;requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},2);
            status.setText("请允许通知，随后自动继续");return;
        }
        if(!Notice.enabled(this)){
            status.setText("请检查通知总开关和问安与求助频道");return;
        }
        if(task==0){Notice.test(this,Notice.NOW);status.setText("请下拉通知栏检查");return;}
        if(test){
            if(Build.VERSION.SDK_INT>=31&&!Probe.allowed(this)){
                new android.app.AlertDialog.Builder(this).setTitle("允许系统按时唤醒小安")
                    .setMessage("仅用于你主动发起的 12 秒本机测试。请允许“闹钟和提醒”，返回后再点一次测试。不会拨号或更改手机音量。")
                    .setNegativeButton("取消",null)
                    .setPositiveButton("去设置",(dialog,which)->{
                        try{
                            openedAlarmSettings=true;
                            startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,
                                    Uri.parse("package:"+getPackageName())));
                        }catch(RuntimeException e){
                            openedAlarmSettings=false;
                            status.setText("请在系统设置搜索“闹钟和提醒”，允许小安提醒后重试");
                        }
                    }).show();
                return;
            }
            status.setText(Probe.startTest(this));return;
        }
        Intent service=new Intent(this,Watch.class);
        String link=familyLink();if(link==null)return;
        service.putExtra("link",link.replace("/link18/care/","/link18/"));
        try{
            stopService(service);startForegroundService(service);
            Notice.record(this,"已请求启动服务");
        }catch(RuntimeException ex){Notice.record(this,"服务未启动 "+ex.getClass().getSimpleName());return;}
        status.setText("接收已启动，请在通知栏检查连接");
    }
    private String localNumber() {
        String n = number.getText().toString().trim();
        if (!n.matches("1[3-9][0-9]{9}")) {
            status.setText("请填写 11 位手机号码"); return null;
        }
        return n;
    }
    private void dial(String n, boolean direct) {
        startActivity(new Intent(direct ? Intent.ACTION_CALL : Intent.ACTION_DIAL, Uri.parse("tel:"+n)));
    }
    private void stop(String label) {
        generation++; getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        number.setEnabled(true); invite.setEnabled(true); status.setText(label);
    }
    @Override protected void onPause() {
        if (!number.isEnabled()) stop("已离开前台，需重新授权");
        main.removeCallbacks(refresh);super.onPause();
    }
    @Override protected void onDestroy() { io.shutdown(); super.onDestroy(); }
    private void trial(){
        if(!number.isEnabled())return;
        String n=localNumber();if(n==null)return;
        if(checkSelfPermission(Manifest.permission.CALL_PHONE)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{Manifest.permission.CALL_PHONE},1);
            status.setText("允许电话权限后，再点试拨确认号码");return;
        }
        new android.app.AlertDialog.Builder(this).setTitle("即将拨打真实电话")
         .setMessage("确认对方同意测试，且号码正确？\n"+n+"\n5 秒后拨出一次，按手机套餐计费。退到后台可取消。")
         .setNegativeButton("取消",null).setPositiveButton("确认试拨",(d,i)->{
            int g=++generation;
            until=SystemClock.elapsedRealtime()+8000;
            number.setEnabled(false);invite.setEnabled(false);
            status.setText("5 秒后拨出，退到后台可取消");
            main.postDelayed(()->{
                if(!active(g))return;
                stop("已提交给系统，请核实对方手机是否响铃");
                try{dial(n,true);}catch(RuntimeException ex){status.setText("拨号失败，请检查通话权限和 SIM 卡");}
            },5000);
         }).show();
    }
    private void arm() {
        if (!number.isEnabled()) return;
        String n = localNumber();
        if (n==null) return;
        String link=invite.getText().toString().trim();
        if (!link.matches("https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/link18/care/#[0-9a-f]{48}")) {
            status.setText("请输入有效的拨号设备专属链接"); return;
        }
        if(checkSelfPermission(Manifest.permission.CALL_PHONE)!=PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CALL_PHONE},1);
            status.setText("授权后请再次点击启动"); return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        until=SystemClock.elapsedRealtime()+900000;
        number.setEnabled(false); invite.setEnabled(false);
        status.setText("连接中"); poll(++generation,link,n);
    }
    private JSONObject request(String link,String event,String action) throws Exception {
        String[] parts=link.split("#");
        HttpsURLConnection c=(HttpsURLConnection)new URL(parts[0]+(event==null?"state":"act")).openConnection();
        c.setConnectTimeout(4500); c.setReadTimeout(5000); c.setInstanceFollowRedirects(false);
        c.setRequestProperty("Authorization","Bearer "+parts[1]);
        try {
            if (event!=null) {
                c.setRequestMethod("POST"); c.setDoOutput(true);
                c.setRequestProperty("Content-Type","application/json");
                try(OutputStream os=c.getOutputStream()){
                    os.write(new JSONObject().put("event",event).put("action",action).toString().getBytes("UTF-8"));
                }
            }
            if(c.getResponseCode()!=200) throw new IOException();
            try(BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))) {
                return new JSONObject(r.readLine());
            }
        } finally { c.disconnect(); }
    }
    private boolean active(int g) {
        if (g!=generation) return false;
        if (SystemClock.elapsedRealtime()<until) return true;
        stop("授权已到期"); return false;
    }
    private void poll(int g,String link,String n) {
        if(!active(g)) return;
        io.execute(()->{
            try {
                String event=request(link,null,null).getString("event");
                if (!event.isEmpty() && request(link,event,"claim").getBoolean("ok")) {
                    main.post(()->{
                        if(!active(g)) return;
                        stop("已提交系统拨号，接通情况请人工核实");
                        String result="launched";
                        try { dial(n,true); }
                        catch(RuntimeException ex) { result="failed";status.setText("拨号失败，请手动联系"); }
                        final String outcome=result;
                        io.execute(()->{try{request(link,event,outcome);}catch(Exception ignored){}});
                    });
                } else again(g,link,n,"等待小安问安结果");
            } catch(Exception ex) { again(g,link,n,"未连接，请检查设备邀请和网络"); }
        });
    }
    private void again(int g,String link,String n,String msg) {
        main.post(()->{
            if (!active(g)) return;
            status.setText(msg);
            main.postDelayed(()->poll(g,link,n),2500);
        });
    }
}
