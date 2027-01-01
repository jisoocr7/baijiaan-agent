package cn.baijiaan.dialer;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;
import okhttp3.*;

final class Net {
    static final String USB = "https://127.0.0.1:18443/link18/";
    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
        .connectTimeout(4,TimeUnit.SECONDS).readTimeout(5,TimeUnit.SECONDS)
        .writeTimeout(5,TimeUnit.SECONDS).pingInterval(3,TimeUnit.SECONDS)
        .followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false).build();
    // Only safe reads may transparently reconnect after the server closes an idle socket.
    private static final OkHttpClient READ=CLIENT.newBuilder().retryOnConnectionFailure(true)
        .callTimeout(6,TimeUnit.SECONDS).build();
    static OkHttpClient client(){ return CLIENT; }
    static String normalize(String input,boolean usb){
        String s=input.trim();
        if(!s.matches("https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/link18/(care/)?#[a-f0-9]{48}"))
            throw new IllegalArgumentException();
        if(usb&&!s.startsWith(USB)) throw new IllegalArgumentException();
        return s.replace("/link18/care/","/link18/");
    }
    static final class Problem extends IOException {
        final int code;
        Problem(int n){ super("HTTP "+n); code=n; }
    }
    static JSONObject request(String link,String path,JSONObject data) throws Exception{
        int sep=link.indexOf('#');
        Request.Builder q=new Request.Builder().url(link.substring(0,sep)+path)
            .header("Authorization","Bearer "+link.substring(sep+1)).cacheControl(CacheControl.FORCE_NETWORK);
        if(data!=null)q.post(RequestBody.create(MediaType.parse("application/json"),data.toString()));
        try(Response r=(data==null?READ:CLIENT).newCall(q.build()).execute()){
            if(!r.isSuccessful()||r.body()==null) throw new Problem(r.code());
            return new JSONObject(r.body().string());
        }
    }
    static String pairUSB(String digits) throws Exception{
        if(!digits.matches("[0-9]{6}")) throw new IllegalArgumentException();
        Request r=new Request.Builder().url(USB+"pair").post(RequestBody.create(
            MediaType.parse("text/plain"),digits)).build();
        try(Response response=client().newCall(r).execute()){
            if(!response.isSuccessful()||response.body()==null)throw new Problem(response.code());
            return normalize(USB+"#"+response.body().string(),true);
        }
    }
}
