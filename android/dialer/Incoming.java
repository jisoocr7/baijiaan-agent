package cn.baijiaan.dialer;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.InputStream;

/** Non-exported view for the currently ringing call only. No household data on the lock screen. */
public final class Incoming extends Activity {
    private String call;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private boolean waitingForUnlock;
    private long expires;

    static boolean allowed(Context c){
        return Build.VERSION.SDK_INT<34||c.getSystemService(NotificationManager.class).canUseFullScreenIntent();
    }
    static boolean mayPresent(Context c){
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        NotificationChannel ch=nm.getNotificationChannel(Notice.CALL);
        return allowed(c)&&nm.areNotificationsEnabled()&&ch!=null&&
            ch.getImportance()>=NotificationManager.IMPORTANCE_HIGH&&
            nm.getCurrentInterruptionFilter()==NotificationManager.INTERRUPTION_FILTER_ALL;
    }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private void mark(String name){
        if((LabConfig.FIELD||getPackageName().endsWith(".isolated")))android.util.Log.i("BJAUsb",name);
    }
    private boolean valid(){return Watch.ringing(call)&&SystemClock.elapsedRealtime()<expires;}
    private final Runnable verify=new Runnable(){
        @Override public void run(){
            if(!valid()){finish();return;}
            ui.postDelayed(this,250);
        }
    };

    private TextView word(String text,int size,int color,boolean bold){
        TextView v=new TextView(this);v.setText(text);v.setTextSize(size);v.setTextColor(color);
        v.setGravity(Gravity.CENTER);if(bold)v.setTypeface(Typeface.DEFAULT_BOLD);return v;
    }
    private Button action(String name,int color,View.OnClickListener click){
        Button b=new Button(this);b.setText(name);b.setTextColor(Color.WHITE);b.setTextSize(21);
        b.setTypeface(Typeface.DEFAULT_BOLD);b.setMinWidth(0);b.setOnClickListener(click);b.setElevation(0);
        GradientDrawable bg=new GradientDrawable();bg.setColor(color);bg.setCornerRadius(dp(32));b.setBackground(bg);
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(0,dp(66),1);params.setMargins(dp(6),0,dp(6),0);
        b.setLayoutParams(params);return b;
    }
    private void answer(){
        if(!valid()){finish();return;}
        Watch.silence();
        KeyguardManager kg=getSystemService(KeyguardManager.class);
        if(kg.isKeyguardLocked()||kg.isDeviceLocked()){
            if(waitingForUnlock)return;
            waitingForUnlock=true;
            kg.requestDismissKeyguard(this,new KeyguardManager.KeyguardDismissCallback(){
                @Override public void onDismissSucceeded(){
                    waitingForUnlock=false;if(!kg.isDeviceLocked())connect();
                }
                @Override public void onDismissCancelled(){waitingForUnlock=false;}
                @Override public void onDismissError(){waitingForUnlock=false;}
            });
        }else connect();
    }
    private void connect(){
        if(valid()&&!isFinishing()&&!isDestroyed())
            startActivity(new Intent(this,Answer.class).putExtra("invitation",call));
        finish();
    }
    private void decline(){
        if(valid()){
            Watch.silence();
            startService(new Intent(this,Watch.class).setAction("decline."+call).putExtra("invitation",call));
        }
        finish();
    }

    @Override protected void onCreate(Bundle saved){
        super.onCreate(saved);
        call=getIntent().getStringExtra("invitation");
        expires=SystemClock.elapsedRealtime()+45000;
        if(!valid()||!mayPresent(this)){finish();return;}
        if(Build.VERSION.SDK_INT>=27){setShowWhenLocked(true);setTurnScreenOn(true);}
        else getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED|WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        int top=0xff252149,bottom=0xff483996;
        getWindow().setStatusBarColor(top);getWindow().setNavigationBarColor(bottom);
        LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.VERTICAL);v.setGravity(Gravity.CENTER_HORIZONTAL);
        v.setPadding(dp(21),dp(64),dp(21),dp(62));
        v.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,new int[]{top,bottom}));
        v.addView(word("百家安",19,0xffe9e5ff,true));
        v.addView(new Space(this),new LinearLayout.LayoutParams(1,0,1));
        ImageView art=new ImageView(this);
        try(InputStream in=getAssets().open("poses.png")){
            BitmapRegionDecoder d=BitmapRegionDecoder.newInstance(in,false);
            int w=d.getWidth()/4,h=d.getHeight()*468/1024,x=(int)((d.getWidth()-w)*.0555);
            art.setImageBitmap(d.decodeRegion(new Rect(x,0,x+w,h),null));d.recycle();
        }catch(Exception e){art.setImageDrawable(getApplicationInfo().loadIcon(getPackageManager()));}
        int h=Math.min(dp(198),getResources().getDisplayMetrics().heightPixels/4);
        v.addView(art,dp(165),h);
        v.addView(word("家人语音来电",30,Color.WHITE,true));
        TextView sub=word("接听后开启麦克风",16,0xffe2dfff,false);sub.setPadding(0,dp(10),0,0);v.addView(sub);
        v.addView(new Space(this),new LinearLayout.LayoutParams(1,0,1.25f));
        TextView quiet=word("仅静音",16,Color.WHITE,false);quiet.setMinHeight(dp(56));quiet.setMinWidth(dp(100));
        quiet.setOnClickListener(x->{Watch.silence();quiet.setText("已静音");});v.addView(quiet);
        LinearLayout actions=new LinearLayout(this);
        actions.addView(action("拒接",0xffc84049,x->decline()));
        actions.addView(action("接听",0xff137861,x->answer()));
        v.addView(actions,-1,-2);
        setContentView(v);
        mark("incoming-created");ui.post(verify);
    }
    @Override protected void onResume(){super.onResume();if(valid())mark("incoming-visible");}
    @Override protected void onDestroy(){ui.removeCallbacksAndMessages(null);super.onDestroy();}
}
