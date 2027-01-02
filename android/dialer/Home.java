package cn.baijiaan.dialer;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.io.InputStream;
import java.text.DateFormat;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** Native household view. Never start listening, acknowledging or calling just by opening it. */
public final class Home extends Activity {
    private static final int INK=0xff211f3d, SUB=0xff625f79, IRIS=0xff5143af, TINT=0xffefedff,
        PAPER=0xfff6f6fb, WHITE=Color.WHITE, RED=0xffac3937, ALERT=0xffffeee4, JADE=0xff16655b;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private String link="", role="", lastCases="";
    private boolean usb, visible, loading, sending, incoming, connected;
    private String ringingId="",pendingAnswer="",requestedAnswer="";
    private long next, liveSince;
    private int generation;
    private int readFailures;
    private Watch.Summary partial;
    private JSONObject board;
    private LinearLayout stack, hero, pairing, phone, watch, follow, soundRow;
    private ScrollView scroll;
    private TextView title, info, badge, error, voice, receive, hint;
    private Button ack, join, hang, mute, speaker, receiveBtn, connect, quiet;
    private Button displayAccess;
    private EditText code;
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private GradientDrawable shape(int color,int r){
        GradientDrawable d=new GradientDrawable();d.setCornerRadius(dp(r));d.setColor(color);return d;
    }
    private LinearLayout box(LinearLayout parent,boolean row){
        LinearLayout v=new LinearLayout(this);v.setOrientation(row?0:1);
        if(row)v.setGravity(Gravity.CENTER_VERTICAL);
        if(parent!=null)parent.addView(v,new LinearLayout.LayoutParams(-1,-2));
        return v;
    }
    private LinearLayout card(LinearLayout parent,int color){
        LinearLayout v=box(parent,false);v.setBackground(shape(color,24));
        v.setPadding(dp(18),dp(15),dp(18),dp(17));((LinearLayout.LayoutParams)v.getLayoutParams()).topMargin=dp(12);
        return v;
    }
    private TextView label(LinearLayout parent,String text,int size,int color,boolean strong){
        TextView v=new TextView(this);v.setTextColor(color);v.setTextSize(size);v.setText(text);
        v.setLineSpacing(dp(2),1);v.setPadding(0,dp(3),0,dp(3));
        if(strong)v.setTypeface(Typeface.DEFAULT_BOLD);
        parent.addView(v,new LinearLayout.LayoutParams(parent.getOrientation()==0?-2:-1,-2));
        return v;
    }
    private Button button(LinearLayout parent,String text,int color,View.OnClickListener click){
        Button b=new Button(this);b.setText(text);b.setAllCaps(false);b.setTextSize(17);
        b.setTypeface(Typeface.DEFAULT_BOLD);b.setMinHeight(dp(50));b.setMinWidth(0);
        b.setTextColor(color==TINT?IRIS:WHITE);
        b.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x22373383),shape(color,16),null));
        b.setElevation(0);b.setStateListAnimator(null);b.setPadding(dp(10),dp(10),dp(10),dp(10));b.setOnClickListener(click);
        boolean row=parent.getOrientation()==0;
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(row?0:-1,-2,row?1:0);
        p.setMargins(row&&parent.getChildCount()>0?dp(9):0,dp(10),0,0);parent.addView(b,p);
        return b;
    }
    private void show(View v,boolean yes){v.setVisibility(yes?View.VISIBLE:View.GONE);}
    private void enabled(View v,boolean on){v.setEnabled(on);v.setAlpha(on?1:.5f);}
    private void warn(String text){error.setText(text);show(error,!text.isEmpty());}
    private void confirm(String text,Runnable ok){
        new AlertDialog.Builder(this).setMessage(text).setNegativeButton("取消",null)
            .setPositiveButton("确认",(d,i)->ok.run()).show();
    }
    private void settings(){
        String diagnostic=Notice.settings(this)+"\n"+Notice.prefs(this).getString("window","暂无接收记录");
        AlertDialog.Builder dlg=new AlertDialog.Builder(this).setTitle("联络设置 · 3.6")
            .setMessage(diagnostic+"\n\n接收期间会增加耗电，系统休眠或网络中断可能延迟提醒。")
            .setPositiveButton("通知设置",(d,i)->{
                try{startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                   .putExtra(Settings.EXTRA_APP_PACKAGE,getPackageName()));}catch(RuntimeException e){warn("请从系统设置打开应用通知");}
            }).setNegativeButton("返回",null);
        if(!link.isEmpty())dlg.setNeutralButton("解除绑定",(d,i)->confirm("结束通话和提醒，清除本机邀请？",this::forget));
        dlg.show();
    }
    private void forget(){
        generation++;loading=sending=false;incoming=connected=false;readFailures=0;partial=null;
        stopService(new Intent(this,Watch.class));VoiceService.hangup(this);
        getSystemService(NotificationManager.class).cancelAll();
        Binding.clear(this);Notice.prefs(this).edit().remove("window").apply();
        link=role=lastCases="";board=null;follow.removeAllViews();
        VoiceService.status="";code.setText("");warn("");reset();
    }
    private void layout(){
        scroll=new ScrollView(this);scroll.setBackgroundColor(PAPER);scroll.setFillViewport(true);
        scroll.setOnApplyWindowInsetsListener((v,in)->{
            v.setPadding(in.getSystemWindowInsetLeft(),in.getSystemWindowInsetTop(),in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());return in;});
        scroll.setClipToPadding(true);stack=box(null,false);stack.setPadding(dp(18),dp(13),dp(18),dp(28));
        scroll.addView(stack);setContentView(scroll);
        LinearLayout header=box(stack,true);ImageView logo=new ImageView(this);
        logo.setImageDrawable(getApplicationInfo().loadIcon(getPackageManager()));
        header.addView(logo,dp(32),dp(32));
        TextView name=label(header,"  百家安",23,INK,true);
        ((LinearLayout.LayoutParams)name.getLayoutParams()).weight=1;
        TextView setup=label(header,"联络设置",15,IRIS,true);setup.setGravity(Gravity.CENTER);
        setup.setMinHeight(dp(48));setup.setMinWidth(dp(76));setup.setOnClickListener(v->settings());
        hero=card(stack,0xffeae7ff);
        LinearLayout head=box(hero,true),copy=box(head,false);
        copy.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        badge=label(copy,"",14,IRIS,true);title=label(copy,"",25,INK,true);info=label(copy,"",15,SUB,false);
        try(InputStream in=getAssets().open("poses.png")){
            BitmapRegionDecoder d=BitmapRegionDecoder.newInstance(in,false);
            int w=d.getWidth()/4,h=d.getHeight()*468/1024,x=(int)((d.getWidth()-w)*.0555);
            ImageView art=new ImageView(this);art.setImageBitmap(d.decodeRegion(new Rect(x,0,x+w,h),null));d.recycle();
            head.addView(art,dp(86),dp(110));
        }catch(Exception ignored){}
        ack=button(hero,"我已看到，回传给小安",IRIS,v->acknowledge());
        quiet=button(hero,"停止本次响铃",TINT,v->Watch.silence());show(quiet,false);
        error=label(stack,"",15,RED,true);warn("");
        pairing=card(stack,WHITE);
        label(pairing,LabConfig.FIELD?"无线连接测试家庭":usb?"连接本机测试家庭":"连接我的家庭",21,INK,true);
        label(pairing,LabConfig.FIELD?"手机和电脑连接同一 Wi-Fi，输入电脑显示的六位配对码。":usb?"用数据线连接电脑，输入电脑上显示的六位配对码。此版本仅连接本机测试服务。":"输入家属或本人专属邀请链接。邀请只在这台手机加密保存。",15,SUB,false);
        code=new EditText(this);code.setSaveEnabled(false);code.setSingleLine();
        code.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        code.setInputType(usb?InputType.TYPE_CLASS_NUMBER|InputType.TYPE_NUMBER_VARIATION_PASSWORD:
            InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        code.setHint(usb?"六位配对码":"家庭邀请链接");code.setTextSize(19);code.setMinHeight(dp(60));
        pairing.addView(code,-1,-2);connect=button(pairing,"连接家庭",IRIS,v->bind());
        phone=card(stack,WHITE);
        label(phone,"家人语音",20,INK,true);voice=label(phone,"",16,SUB,false);
        join=button(phone,"呼叫家人",IRIS,v->startCall());
        soundRow=box(phone,true);mute=button(soundRow,"静音",TINT,v->VoiceService.toggleMute());
        speaker=button(soundRow,"免提",TINT,v->VoiceService.toggleSpeaker());
        hang=button(phone,"挂断",RED,v->VoiceService.hangup(this));
        watch=card(stack,WHITE);label(watch,"锁屏提醒",20,INK,true);
        receive=label(watch,"",15,SUB,false);
        label(watch,"求助显示通知卡片，来电可全屏接听。声振遵循系统设置。",14,SUB,false);
        receiveBtn=button(watch,"开启 75 分钟接收",TINT,v->listen());
        displayAccess=button(watch,"允许来电全屏显示",TINT,v->{
            if(Build.VERSION.SDK_INT>=34){
                try{startActivity(new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT,Uri.parse("package:"+getPackageName())));}
                catch(RuntimeException e){warn("请在系统设置中搜索“全屏通知”，选择百家安");}
            }
        });
        show(displayAccess,false);
        button(watch,"求助通知设置",TINT,v->{
            try{startActivity(new Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE,getPackageName())
                    .putExtra(Settings.EXTRA_CHANNEL_ID,Notice.ALERT));}
            catch(RuntimeException e){settings();}
        });
        if("xiaomi".equalsIgnoreCase(Build.MANUFACTURER)){
            button(watch,"小米来电显示权限",TINT,v->{
                try{startActivity(new Intent("miui.intent.action.APP_PERM_EDITOR")
                        .setPackage("com.miui.securitycenter").putExtra("extra_pkgname",getPackageName()));}
                catch(RuntimeException e){settings();}
            });
            label(watch,"来电不亮屏时，检查「后台弹出界面」和「锁屏显示」。",14,SUB,false);
        }
        follow=box(stack,false);
        hint=label(stack,"",14,SUB,false);
    }
    private void reset(){
        boolean bound=!link.isEmpty();
        show(pairing,!bound);show(phone,bound);show(watch,bound);show(follow,bound);
        show(ack,false);badge.setText(LabConfig.FIELD?"Wi-Fi  ·  隔离测试":usb?"USB  ·  隔离测试":"百家安  ·  家庭联络");
        hero.setBackground(shape(0xffeae7ff,24));
        title.setText(bound?"正在同步":"和家人保持联系");
        info.setText(bound?"正在获取家庭状态":"接收提醒，联系家人。");
        hint.setText(bound?"双方接听后才传送语音，单次最多 5 分钟。":"");
        connect.setEnabled(true);next=0;update();
    }
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);usb=(LabConfig.FIELD||getPackageName().endsWith(".isolated"));
        getWindow().setStatusBarColor(PAPER);getWindow().setNavigationBarColor(PAPER);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        Notice.channels(this);layout();link=Binding.load(this,usb);reset();
    }
    @Override protected void onNewIntent(Intent i){super.onNewIntent(i);scroll.scrollTo(0,0);next=0;}
    @Override protected void onResume(){
        show(displayAccess,!Incoming.allowed(this));
        if(usb)android.util.Log.i("BJAUsb",Incoming.allowed(this)?"full-permission-allowed":"full-permission-needed");
        super.onResume();visible=true;next=0;
        String accepted=Answer.take();
        if(!accepted.isEmpty())pendingAnswer=accepted;
        main.post(tick);
    }
    @Override protected void onPause(){visible=false;main.removeCallbacks(tick);super.onPause();}
    @Override protected void onDestroy(){generation++;io.shutdownNow();super.onDestroy();}
    private final Runnable tick=new Runnable(){
        @Override public void run(){
            if(!visible)return;
            if(readFailures>0&&!sending&&!link.isEmpty()){
                Watch.Summary snapshot=Watch.freshSummary(link);
                if(snapshot!=null&&snapshot!=partial)showSummary(snapshot);
                else if(snapshot==null&&partial!=null){
                    partial=null;
                    unavailable("实时数据已过期，正在重新连接");
                    next=0;
                }
            }
            if(!link.isEmpty()&&!loading&&!sending&&SystemClock.elapsedRealtime()>=next)fetch(link,false);
            update();main.postDelayed(this,400);
        }
    };
    private void update(){
        show(quiet,Watch.audible());
        if(link.isEmpty())return;
        boolean active=VoiceService.active(), live=VoiceService.live();
        show(soundRow,live);show(hang,active);show(join,!active);
        enabled(join,connected);join.setText(incoming?"接听家人语音":"呼叫家人");
        if(!live)liveSince=0;
        else if(liveSince==0)liveSince=SystemClock.elapsedRealtime();
        String s=VoiceService.status;
        if(live){
            long t=(SystemClock.elapsedRealtime()-liveSince)/1000;
            s+=String.format(Locale.ROOT,"  %02d:%02d",t/60,t%60);
            mute.setText(VoiceService.muted()?"取消静音":"静音");speaker.setText(VoiceService.speaker()?"关闭免提":"免提");
        }
        voice.setText(incoming&&!active?"家人正在呼叫你":s.isEmpty()?"双方接听后开启麦克风":s);
        voice.setTextColor(incoming||live?JADE:SUB);
        receive.setText(Watch.active()?Watch.status:Watch.status+" · 仅开启期间接收求助和来电");
        receiveBtn.setText(Watch.active()?"停止接收":"开启 75 分钟接收");enabled(receiveBtn,connected||Watch.active());
    }
    private void bind(){
        if(loading)return;
        String value=code.getText().toString().trim();
        if(value.isEmpty()){warn(usb?"请填写六位配对码":"请输入家庭邀请");return;}
        connect.setEnabled(false);warn("正在核对家庭授权…");fetch(value,true);
    }
    private String message(Exception e){
        if(e instanceof Net.Problem){
            int n=((Net.Problem)e).code;
            if(n==401||n==403)return usb?"配对码错误或已失效，请重新配对":"家庭授权无效或已过期，请重新绑定";
            if(n==409)return "处理进度有变化，请刷新后再确认";
            if(n==404)return "此服务尚未启用家庭联络";
        }
        if(e instanceof IllegalArgumentException)return usb?"请输入六位配对码":"请检查家庭邀请格式与角色";
        if(LabConfig.FIELD){
            if(e instanceof javax.net.ssl.SSLException)
                return "测试证书不匹配。请核对联测版本和电脑端证书。";
            if(e instanceof java.net.SocketTimeoutException)
                return "连接超时。请确认手机能直接访问电脑，部分校园网会隔离设备。";
            if(e instanceof java.net.ConnectException||e instanceof java.net.NoRouteToHostException)
                return "无法连接联测电脑。请检查热点连接和电脑上的联测窗口。";
        }
        return LabConfig.FIELD?"暂时无法同步，请检查 Wi-Fi 和电脑服务":usb?"暂时无法同步，请检查数据线和电脑服务":"暂时无法同步，请直接电话联系家人";
    }
    private void fetch(String value,boolean bind){
        loading=true;int g=generation;
        io.execute(()->{
            try{
                String l=bind?(usb?Net.pairUSB(value):Net.normalize(value,false)):value;
                JSONObject s=Net.request(l,"care/state",null);String who=s.getString("role");
                if(!"reader".equals(who)&&!"elder".equals(who))throw new IllegalArgumentException();
                JSONObject d=who.equals("reader")?Net.request(l,"state",null):new JSONObject();
                main.post(()->{
                    if(g!=generation)return;
                    if(bind){
                        try{Binding.save(this,l);}catch(Exception e){failed("本机无法安全保存授权，请重新配对");return;}
                        link=l;code.setText("");code.clearFocus();
                        getSystemService(android.view.inputmethod.InputMethodManager.class).hideSoftInputFromWindow(code.getWindowToken(),0);
                        reset();
                    }
                    loading=false;next=SystemClock.elapsedRealtime()+2200;
                    if(!sending){readFailures=0;partial=null;render(who,s,d);}
                });
            }catch(Exception e){main.post(()->{
                if(g!=generation)return;
                int status=e instanceof Net.Problem?((Net.Problem)e).code:0;
                if(usb)android.util.Log.i("BJAUsb","read-failed "+e.getClass().getSimpleName()+" "+status);
                if(bind||!(e instanceof java.io.IOException)||(status>=400&&status<500&&status!=429)){
                    failed(message(e));return;
                }
                loading=false;
                if(sending)return;
                readFailures++;
                next=SystemClock.elapsedRealtime()+(readFailures==1?800:3000);
                Watch.Summary snapshot=Watch.freshSummary(link);
                if(snapshot!=null)showSummary(snapshot);
                else unavailable(readFailures==1?"家庭状态刷新中，请稍候":message(e));
            });}
        });
    }
    private void showSummary(Watch.Summary snapshot){
        partial=snapshot;
        render(snapshot.care.optString("role"),snapshot.care,snapshot.board);
        if(usb)android.util.Log.i("BJAUsb","summary-active");
    }
    private void failed(String m){
        partial=null;readFailures=0;
        loading=false;next=SystemClock.elapsedRealtime()+4500;connect.setEnabled(true);
        unavailable(m);
    }
    private void unavailable(String m){
        warn(m);
        connected=incoming=false;show(ack,false);show(follow,false);
        if(!link.isEmpty()){
            if(title.getCurrentTextColor()!=RED)title.setText(readFailures==1?"正在同步":"连接待恢复");
            else title.setText("上次有求助，请联系家人");
            info.setText("上次状态暂无法核实");
        }
        update();
    }
    private void render(String who,JSONObject s,JSONObject d){
        warn("");role=who;connected=true;board=d;
        boolean reader=role.equals("reader"), online=d.optBoolean("online");
        int state=d.optInt("s",-1);JSONArray rows=s.optJSONArray("cases");
        boolean urgent=false;
        if(rows!=null)for(int i=0;i<rows.length();i++){
            JSONObject r=rows.optJSONObject(i);if(r!=null&&(r.optInt("kind")==4||r.optString("visit").equals("urgent")))urgent=true;
        }
        boolean call=s.optBoolean("incoming")&&!VoiceService.active();
        ringingId=call?s.optString("incoming_id",""):"";
        if(call&&!incoming)scroll.scrollTo(0,0);
        incoming=call;badge.setText((usb?"隔离测试  ·  ":"")+(reader?"家属端":"本人端"));
        boolean seen=d.optInt("got")==1;
        String[] states={"小安在守护","正在问候","等待家人回应","本人已报平安","收到求助","问安待确认","请检查设备","正在识别"};
        String heading=state>=0&&state<states.length?states[state]:"等待设备连接";
        if(!online)heading=state<0?"等待设备连接":"设备离线";
        if(state==4&&seen&&!urgent)heading="求助已读";
        if(urgent)heading="请尽快联系家人";
        title.setText(reader?heading:"小安在这里");
        String note=!online?"当前没有实时数据":d.optInt("board")==1?"小安已收到回执":seen?"家人已读":"设备在线";
        if(!online&&state==4)note=urgent?"上次记录有求助，请核实":"上次求助已读";
        info.setText(reader?note:"想念家人时，点下方按钮通话。");
        hero.setBackground(shape(urgent?ALERT:0xffeae7ff,24));title.setTextColor(urgent?RED:INK);
        show(ack,reader&&(state==4||state==5)&&!seen);
        show(follow,reader);hint.setText(reader?"已读会回传小安。核实平安后再结束跟进。\n网络语音单次最多 5 分钟。":"网络语音单次最多 5 分钟。");
        String key=rows==null?"":rows.toString();
        if(partial!=null){
            show(follow,false);
            hint.setText("正在接收实时提醒。跟进详情暂时无法刷新，系统将自动重试。");
        }else if(!key.equals(lastCases)){
            follow.removeAllViews();lastCases=key;
            if(rows!=null)for(int i=0;i<rows.length();i++){JSONObject r=rows.optJSONObject(i);if(r!=null)incident(r);}
        }
        update();
        if(visible&&!pendingAnswer.isEmpty()){
            String request=pendingAnswer;pendingAnswer="";
            if(request.equals(ringingId))startCall();
            else Toast.makeText(this,"这通来电已结束",Toast.LENGTH_SHORT).show();
        }
    }
    private void incident(JSONObject r){
        LinearLayout v=card(follow,WHITE);String id=r.optString("event"),visit=r.optString("visit"),callback=r.optString("callback");
        label(v,r.optInt("kind")==4?"求助跟进":"问安跟进",20,INK,true);
        String stamp=DateFormat.getDateTimeInstance(DateFormat.SHORT,DateFormat.SHORT).format(new Date(r.optLong("started")*1000L));
        label(v,stamp+(callback.isEmpty()?"":callback.equals("connected")?"  ·  已记录接通":"  ·  未接听"),14,SUB,false);
        if(!visit.isEmpty()){
            String phase;
            switch(visit){
                case "accept":phase="协助人已接单";break;
                case "arrive":phase="协助人已到场";break;
                case "urgent":phase="现场仍需帮助";break;
                case "safe":phase="协助人已反馈平安，请核实";break;
                default:phase="已请求协助";
            }
            label(v,phase,16,INK,true);
        }
        LinearLayout row=box(v,true);
        button(row,"记录已接通",TINT,x->act(id,"connected"));
        button(row,"记录未接听",TINT,x->act(id,"missed"));
        if(visit.isEmpty())button(v,"请求亲友协助",TINT,x->confirm("将此事交给已绑定的协助人跟进？",()->act(id,"request")));
        if("connected".equals(callback)||"safe".equals(visit))
            button(v,"核实平安并结束",JADE,x->confirm("已联系本人并确认平安？",()->act(id,"resolve")));
    }
    private void acknowledge(){
        Watch.silence();
        if(board==null)return;
        Map<String,Object> m=new HashMap<>();m.put("id",board.optLong("id"));m.put("s",board.optInt("s"));
        post("seen",new JSONObject(m));
    }
    private void act(String event,String action){
        Map<String,String> m=new HashMap<>();m.put("event",event);m.put("action",action);post("care/act",new JSONObject(m));
    }
    private void post(String path,JSONObject body){
        if(!connected||sending)return;
        sending=true;int g=generation;String l=link;
        io.execute(()->{
            String result="操作已记录";
            try{Net.request(l,path,body);}catch(Exception e){result=message(e);}
            final String text=result;
            main.post(()->{if(g==generation){sending=false;next=0;Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}});
        });
    }
    private void listen(){
        if(Watch.active()){stopService(new Intent(this,Watch.class));return;}
        if(!connected||!visible)return;
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},11);return;
        }
        if(!Notice.enabled(this)){settings();return;}
        try{startForegroundService(new Intent(this,Watch.class).putExtra("link",link));}
        catch(RuntimeException e){Toast.makeText(this,"提醒服务未启动，请检查权限",Toast.LENGTH_LONG).show();}
    }
    private void startCall(){
        if(!connected||!visible||VoiceService.active())return;
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            requestedAnswer=ringingId;
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},12);return;
        }
        Watch.silence();Watch.dismissIncoming(this);incoming=false;
        VoiceService.start(this,link.replace("/link18/#","/link18/care/#"),ringingId);update();
    }
    @Override public void onRequestPermissionsResult(int id,String[] p,int[] r){
        super.onRequestPermissionsResult(id,p,r);
        if(r.length==0||r[0]!=PackageManager.PERMISSION_GRANTED){
            Toast.makeText(this,id==12?"未获麦克风权限，未开始通话":"未获通知权限，未开启接收",Toast.LENGTH_LONG).show();return;
        }
        main.postDelayed(()->{
            if(!visible||!connected)return;
            if(id==11)listen();
            else if(id==12&&ringingId.equals(requestedAnswer))startCall();
        },350);
    }
}
