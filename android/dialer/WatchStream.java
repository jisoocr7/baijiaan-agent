package cn.baijiaan.dialer;

import android.os.Handler;
import android.os.SystemClock;
import org.json.JSONObject;
import okhttp3.*;
import java.util.concurrent.TimeUnit;

/** Server initiates delivery over an authenticated TLS session. HTTP remains the fallback. */
final class WatchStream {
    interface Sink {
        void frame(JSONObject care,JSONObject board);
        void denied();
    }
    private final Handler handler;
    private final Sink sink;
    private final String auth;
    private final Request req;
    private final OkHttpClient http=Net.client().newBuilder().pingInterval(10,TimeUnit.SECONDS).build();
    private WebSocket current;
    private volatile long last=-1;
    private boolean stopped;
    private int delay=2;

    WatchStream(String link,Handler handler,Sink sink){
        this.handler=handler;this.sink=sink;
        String[] parts=link.split("#");
        req=new Request.Builder().url(parts[0].replace("/link18/care/","/link18/")+"care/updates").build();
        auth="Bearer "+parts[1];
    }
    boolean fresh(){
        long t=last;return t>=0&&SystemClock.elapsedRealtime()-t<16000;
    }
    void start(){
        if(stopped||current!=null)return;
        current=http.newWebSocket(req,new WebSocketListener(){
            @Override public void onOpen(WebSocket ws,Response r){
                handler.post(()->{if(current==ws&&!ws.send(auth))lost(ws,0);});
            }
            @Override public void onMessage(WebSocket ws,String text){
                handler.post(()->{
                    if(current!=ws)return;
                    try{
                        if(text.length()>524288){lost(ws,0);return;}
                        JSONObject f=new JSONObject(text),data=f.getJSONObject("care"),b=f.optJSONObject("board");
                        boolean elder="elder".equals(data.getString("role"));
                        if(!data.has("incoming")||(!elder&&(!"reader".equals(data.getString("role"))||b==null))){
                            lost(ws,0);return;
                        }
                        last=SystemClock.elapsedRealtime();delay=2;sink.frame(data,b);
                    }catch(org.json.JSONException e){lost(ws,0);}
                });
            }
            @Override public void onFailure(WebSocket ws,Throwable t,Response r){
                handler.post(()->lost(ws,0));
            }
            @Override public void onClosing(WebSocket ws,int code,String reason){
                handler.post(()->lost(ws,code));
            }
        });
        WebSocket attempt=current;
        handler.postDelayed(new Runnable(){
            @Override public void run(){
                if(stopped||current!=attempt)return;
                if(!fresh()){lost(attempt,0);return;}
                handler.postDelayed(this,2000);
            }
        },15000);
    }
    private void lost(WebSocket ws,int code){
        if(current!=ws||stopped)return;
        current=null;last=-1;ws.cancel();
        if(code==1008){sink.denied();return;}
        handler.postDelayed(this::start,delay*1000L);
        delay=Math.min(delay*2,30);
    }
    void stop(){
        stopped=true;last=-1;
        if(current!=null){current.cancel();current=null;}
    }
}
