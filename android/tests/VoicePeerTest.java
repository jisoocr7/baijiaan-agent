package cn.baijiaan.dialer;

import java.io.BufferedReader;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.net.Proxy;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;
import okhttp3.OkHttpClient;
import okio.ByteString;

/** Isolated fixture only. Args: loopback port and PEM. Stdin: ephemeral reader, elder, helper tokens. */
public final class VoicePeerTest implements VoicePeer.Listener {
    private final VoicePeer peer = new VoicePeer(this);
    private final CountDownLatch waiting = new CountDownLatch(1);
    private final CountDownLatch live = new CountDownLatch(1);
    private final CountDownLatch done = new CountDownLatch(1);
    private volatile String result;

    @Override public void waiting() { waiting.countDown(); }
    @Override public void connected() { live.countDown(); }
    @Override public void finished(String reason) { result = reason; done.countDown(); }

    private static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    private static void await(CountDownLatch signal) throws InterruptedException {
        check(signal.await(4, TimeUnit.SECONDS));
    }

    public static void main(String[] args) throws Exception {
        Thread watchdog = new Thread(() -> {
            try { Thread.sleep(25000); } catch (InterruptedException ignored) { return; }
            System.err.println("FAIL missing voice frame or cleanup");
            System.exit(1);
        });
        watchdog.setDaemon(true);
        watchdog.start();
        String base = "https://127.0.0.1:" + Integer.parseInt(args[0]) + "/link18/care/#";
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, "UTF-8"));
        String reader = base + in.readLine(), elder = base + in.readLine(), helper = base + in.readLine();
        check(!VoicePeer.valid(reader.replace("https:", "http:")));
        check(!VoicePeer.valid(base));
        check(!VoicePeer.valid(reader + "&redirect"));
        KeyStore trust = KeyStore.getInstance(KeyStore.getDefaultType());
        trust.load(null, null);
        try (FileInputStream cert = new FileInputStream(args[1])) {
            trust.setCertificateEntry("local", CertificateFactory.getInstance("X.509").generateCertificate(cert));
        }
        TrustManagerFactory factory = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trust);
        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(null, factory.getTrustManagers(), null);
        OkHttpClient client = new OkHttpClient.Builder()
                .sslSocketFactory(ssl.getSocketFactory(), (X509TrustManager) factory.getTrustManagers()[0])
                .followRedirects(false).followSslRedirects(false).proxy(Proxy.NO_PROXY).build();
        VoicePeerTest caller = new VoicePeerTest(), receiver = new VoicePeerTest();
        VoicePeerTest duplicate = new VoicePeerTest(), forbidden = new VoicePeerTest();
        try {
            if (args.length == 3 && "--board".equals(args[2])) {
                String call = in.readLine();
                check(call.matches("[a-f0-9]{24}"));
                receiver.peer.open(client, reader, call);
                await(receiver.live);
                ByteBuffer outgoing = ByteBuffer.allocate(VoicePeer.BYTES).order(ByteOrder.LITTLE_ENDIAN);
                while (outgoing.remaining() > 0) outgoing.putShort((short)-81);
                for (int i=0; i<16; i++) {
                    receiver.peer.transmit(outgoing.array());
                    ByteBuffer frame = receiver.peer.take().asByteBuffer().order(ByteOrder.LITTLE_ENDIAN);
                    check(frame.remaining()==VoicePeer.BYTES);
                    while (frame.remaining()>0) check(frame.getShort()==23);
                }
                // Give the speaker time to drain the last block before hanging up.
                Thread.sleep(220);
                receiver.peer.close();
                System.out.println("PASS board session: 16 PCM frames in each direction");
                return;
            }
            forbidden.peer.open(client, helper);
            await(forbidden.done);
            check(forbidden.live.getCount() == 1 && forbidden.result.contains("占用"));
            caller.peer.open(client, reader);
            await(caller.waiting);
            duplicate.peer.open(client, reader);
            await(duplicate.done);
            check(duplicate.live.getCount() == 1 && duplicate.result.contains("占用"));
            byte[] source = new byte[VoicePeer.BYTES];
            Arrays.fill(source, (byte) 41);
            for (int i = 0; i < 6; i++) {
                check(!caller.peer.live());
                caller.peer.transmit(source);
                caller.peer.heartbeat();
                Thread.sleep(950);
            }
            receiver.peer.open(client, elder);
            await(caller.live);
            await(receiver.live);
            check(caller.peer.live() && receiver.peer.live());
            caller.peer.transmit(new byte[8]); // rejected locally
            Arrays.fill(source, (byte) 27);
            caller.peer.transmit(source);
            check(receiver.peer.take().equals(ByteString.of(source)));
            Arrays.fill(source, (byte) 13);
            receiver.peer.transmit(source);
            check(caller.peer.take().equals(ByteString.of(source)));
            caller.peer.toggleMute();
            check(caller.peer.muted());
            caller.peer.transmit(source);
            check(receiver.peer.take().equals(ByteString.of(new byte[VoicePeer.BYTES])));
            caller.peer.toggleMute();
            caller.peer.transmit(source);
            check(receiver.peer.take().equals(ByteString.of(source)));
            receiver.peer.close();
            await(caller.done);
            check("对方已挂断".equals(caller.result) && !caller.peer.live() && !receiver.peer.live());
            System.out.println("PASS loopback WSS: roles, duplicate rejection, waiting > 5 s, duplex PCM, mute, resume and teardown");
        } finally {
            caller.peer.close();
            receiver.peer.close();
            duplicate.peer.close();
            forbidden.peer.close();
            client.dispatcher().executorService().shutdownNow();
            client.connectionPool().evictAll();
        }
    }
}
