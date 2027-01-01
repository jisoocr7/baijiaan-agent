package cn.baijiaan.dialer;

import java.util.concurrent.ArrayBlockingQueue;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.WebSocket;
import okhttp3.WebSocketListener;
import okio.ByteString;

/** The same mono PCM contract as /link18/care/voice. No Android or audio device dependencies. */
final class VoicePeer extends WebSocketListener {
    static final int RATE = 16000, BYTES = 2048;
    private static final ByteString SILENCE = ByteString.of(new byte[BYTES]);
    interface Listener {
        void waiting();
        void connected();
        void finished(String reason);
    }
    private final Listener listener;
    private final ArrayBlockingQueue<ByteString> inbound = new ArrayBlockingQueue<>(5);
    private WebSocket socket;
    private String authorization;
    private boolean connected, authenticated, ended, muted;

    VoicePeer(Listener listener) { this.listener = listener; }

    static boolean valid(String link) {
        return link != null && link.matches("https://[A-Za-z0-9.-]+(:[0-9]{1,5})?/link18/care/#[a-f0-9]{48}");
    }

    synchronized void open(OkHttpClient client, String link) {
        open(client,link,"");
    }
    synchronized void open(OkHttpClient client, String link,String answer) {
        if (socket != null || ended || !valid(link)) throw new IllegalArgumentException();
        int split = link.indexOf('#');
        Request.Builder request = new Request.Builder().url(link.substring(0, split) + "voice");
        if(!answer.isEmpty())request.header("X-Family-Answer",answer);
        authorization = "Bearer " + link.substring(split + 1);
        socket = client.newWebSocket(request.build(), this);
    }

    @Override public synchronized void onOpen(WebSocket ws, Response response) {
        if (ended || socket != ws) { ws.cancel(); return; }
        authenticated = ws.send(authorization);
        authorization = null;
        if (!authenticated) finish("语音连接失败");
    }

    @Override public synchronized void onMessage(WebSocket ws, String kind) {
        if (ended || socket != ws) return;
        if ("waiting".equals(kind) && !connected) listener.waiting();
        else if ("live".equals(kind) && !connected) {
            connected = true;
            listener.connected();
        } else if ("declined".equals(kind)) finish("对方已拒接");
        else if ("ended".equals(kind)) finish("对方已挂断");
        else finish("语音状态异常");
    }

    @Override public synchronized void onMessage(WebSocket ws, ByteString bytes) {
        if (ended || socket != ws || !connected) return;
        if (bytes.size() != BYTES) { finish("语音格式不兼容"); return; }
        // Keep latency bounded if the audio device stalls or the connection catches up.
        if (!inbound.offer(bytes)) {
            inbound.poll();
            inbound.offer(bytes);
        }
    }

    ByteString take() throws InterruptedException { return inbound.take(); }
    synchronized boolean live() { return connected && !ended; }
    synchronized boolean muted() { return muted; }
    synchronized void toggleMute() { if (live()) muted = !muted; }

    synchronized void heartbeat() {
        if (!ended && authenticated && !connected) send(SILENCE);
    }

    synchronized void transmit(byte[] frame) {
        if (live() && frame.length == BYTES) send(muted ? SILENCE : ByteString.of(frame));
    }

    private void send(ByteString frame) {
        if (socket.queueSize() < 4L * BYTES && !socket.send(frame)) finish("语音连接已断开");
    }

    @Override public synchronized void onClosing(WebSocket ws, int code, String reason) {
        finish(code == 1008 ? "邀请已失效或通话已占用" : "语音已结束");
    }
    @Override public synchronized void onFailure(WebSocket ws, Throwable cause, Response response) {
        finish("语音连接中断，请检查网络或直接电话联系");
    }

    synchronized void close() { finish(null); }

    private void finish(String reason) {
        if (ended) return;
        ended = true;
        authorization = null;
        inbound.clear();
        if (socket != null && (!authenticated || !socket.close(1000, null))) socket.cancel();
        if (reason != null) listener.finished(reason);
    }
}
