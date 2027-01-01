package cn.baijiaan.dialer;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;

/** Private notification destination. The exported launcher never trusts intent extras. */
public final class Answer extends Activity {
    private static String pending="";
    private static long expires;

    static String take(){
        String token=pending;pending="";
        return SystemClock.elapsedRealtime()<expires?token:"";
    }
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        String id=getIntent().getStringExtra("invitation");
        if(id!=null&&id.matches("[a-f0-9]{24}")&&Watch.ringing(id)){
            pending=id;expires=SystemClock.elapsedRealtime()+10000L;
        }
        startActivity(new Intent(this,Home.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
        finish();
    }
}
