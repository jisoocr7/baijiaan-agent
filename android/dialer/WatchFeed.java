package cn.baijiaan.dialer;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Reads the server only. No receipt, claim, dial or answer request is ever made here. */
final class WatchFeed {
    static final class Denied extends IOException { }
    private final OkHttpClient client;
    private final String base,auth;
    private Call pending;
    private boolean stopped;

    WatchFeed(OkHttpClient http,String link){
        if(link==null||!link.matches("https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/link18/(care/)?#[0-9a-f]{48}"))
            throw new IllegalArgumentException("Invalid invitation");
        String[] parts=link.split("#");
        base=parts[0].replace("/link18/care/","/link18/");
        auth="Bearer "+parts[1];
        client=http.newBuilder().followRedirects(false).followSslRedirects(false)
                .callTimeout(4,TimeUnit.SECONDS).build();
    }
    synchronized void stop(){
        stopped=true;
        if(pending!=null)pending.cancel();
    }
    private JSONObject get(String path) throws IOException,JSONException {
        Call call=client.newCall(new Request.Builder().url(base+path)
                .header("Authorization",auth).header("Cache-Control","no-store").build());
        synchronized(this){
            if(stopped)throw new IOException();
            pending=call;
        }
        try(Response r=call.execute()){
            if(r.code()==401||r.code()==403)throw new Denied();
            if(r.code()==404 && "care/state".equals(path))return null;
            if(r.code()!=200||r.body()==null)throw new IOException();
            if(r.body().source().request(512*1024+1L))throw new IOException();
            return new JSONObject(r.body().string());
        }finally{synchronized(this){pending=null;}}
    }
    JSONObject contact() throws IOException,JSONException {
        JSONObject care=get("care/state");
        if(care!=null && !"reader".equals(care.getString("role")) && !"elder".equals(care.getString("role")))
            throw new Denied();
        return care;
    }
    JSONObject board() throws IOException,JSONException {return get("state");}

    static WatchPlan.Frame combine(WatchPlan plan,JSONObject care,JSONObject board) throws JSONException {
        WatchPlan.Frame frame=new WatchPlan.Frame();
        boolean online=board.getBoolean("online");
        int state=board.getInt("s");
        String raw="board-"+board.optLong("id",-1);
        boolean read=board.optInt("got")==1;
        plan.board(frame,raw,state,online&&board.optBoolean("recent",board.optLong("age",0)<=1800),
                board.optInt("src"),board.optInt("fresh")==1,read,care==null);
        if(care==null)return frame;
        JSONArray rows=care.getJSONArray("cases");
        for(int i=0;i<rows.length();i++){
            JSONObject row=rows.getJSONObject(i);
            String event=row.getString("event");
            int kind=row.getInt("kind");
            JSONObject jobs=row.getJSONObject("notifications");
            plan.incident(frame,event,kind,row.optString("visit"),jobs.has("check"),
                    row.optBoolean("seen")||raw.equals(event)&&read&&state==kind);
        }
        return frame;
    }
}
