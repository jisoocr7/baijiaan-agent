package cn.baijiaan.dialer;

import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFocusRequest;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.AudioTrack;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.Process;
import java.util.function.Consumer;

/** Owned by one live call only. Each worker releases the device it opened. */
final class VoiceAudio {
    private static final int RATE = VoicePeer.RATE, SIZE = VoicePeer.BYTES;
    private static final int PCM = AudioFormat.ENCODING_PCM_16BIT;
    private static final int IN = AudioFormat.CHANNEL_IN_MONO, OUT = AudioFormat.CHANNEL_OUT_MONO;
    private final AudioAttributes attributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    private final AudioManager audio;
    private final VoicePeer peer;
    private final Consumer<String> fail;
    private final AudioFocusRequest focus;
    private final Thread capture = new Thread(this::capture, "Family microphone");
    private final Thread output = new Thread(this::play, "Family speaker");
    private boolean focused, modeChanged, originalSpeaker, routeChanged;
    private int originalMode;
    private volatile boolean stopped;

    VoiceAudio(AudioManager audio, VoicePeer peer, Consumer<String> fail) {
        this.audio = audio;
        this.peer = peer;
        this.fail = fail;
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
                .setAudioAttributes(attributes)
                .setOnAudioFocusChangeListener(change -> {
                    if (!stopped && change < 0) fail.accept("语音被其他通话或音频打断");
                }).build();
    }

    void start() {
        originalMode = audio.getMode();
        if (originalMode == AudioManager.MODE_IN_CALL ||
                audio.requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED)
            throw new IllegalStateException();
        focused = true;
        originalSpeaker = audio.isSpeakerphoneOn();
        audio.setMode(AudioManager.MODE_IN_COMMUNICATION);
        modeChanged = true;
        capture.start();
        output.start();
    }

    boolean speaker() {
        if (Build.VERSION.SDK_INT >= 31) {
            AudioDeviceInfo device = audio.getCommunicationDevice();
            return device != null && device.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER;
        }
        return audio.isSpeakerphoneOn();
    }

    boolean toggleSpeaker() {
        boolean on = !speaker();
        if (Build.VERSION.SDK_INT >= 31) {
            int type = on ? AudioDeviceInfo.TYPE_BUILTIN_SPEAKER : AudioDeviceInfo.TYPE_BUILTIN_EARPIECE;
            for (AudioDeviceInfo device : audio.getAvailableCommunicationDevices()) {
                if (device.getType() == type && audio.setCommunicationDevice(device)) {
                    routeChanged = true;
                    return true;
                }
            }
            return false;
        }
        audio.setSpeakerphoneOn(on);
        routeChanged = true;
        return true;
    }

    private AudioFormat format(int channels) {
        return new AudioFormat.Builder().setEncoding(PCM).setSampleRate(RATE)
                .setChannelMask(channels).build();
    }

    private static int buffer(int minimum) {
        if (minimum <= 0) throw new IllegalStateException();
        return Math.max(SIZE * 2, minimum);
    }

    private void capture() {
        AudioRecord mic = null;
        try {
            Process.setThreadPriority(Process.THREAD_PRIORITY_AUDIO);
            if (stopped || !peer.live()) return;
            mic = new AudioRecord.Builder()
                    .setAudioSource(MediaRecorder.AudioSource.VOICE_COMMUNICATION)
                    .setAudioFormat(format(IN))
                    .setBufferSizeInBytes(buffer(AudioRecord.getMinBufferSize(RATE, IN, PCM)))
                    .build();
            if (stopped || !peer.live()) return;
            mic.startRecording();
            if (mic.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING)
                throw new IllegalStateException();
            byte[] frame = new byte[SIZE];
            while (!stopped && peer.live()) {
                int offset = 0;
                boolean silent = peer.muted();
                while (!stopped && offset < SIZE) {
                    int n = mic.read(frame, offset, SIZE - offset, AudioRecord.READ_NON_BLOCKING);
                    if (n < 0) throw new IllegalStateException();
                    if (n == 0) Thread.sleep(8);
                    offset += n;
                    silent |= peer.muted();
                }
                if (!stopped) peer.transmit(silent ? new byte[SIZE] : frame);
            }
        } catch (InterruptedException ended) {
            Thread.currentThread().interrupt();
        } catch (RuntimeException e) {
            if (!stopped) fail.accept("无法使用麦克风，请检查权限或其他通话");
        } finally {
            if (mic != null) mic.release();
        }
    }

    private void play() {
        AudioTrack track = null;
        try {
            Process.setThreadPriority(Process.THREAD_PRIORITY_AUDIO);
            track = new AudioTrack.Builder().setAudioAttributes(attributes)
                    .setAudioFormat(format(OUT)).setTransferMode(AudioTrack.MODE_STREAM)
                    .setBufferSizeInBytes(buffer(AudioTrack.getMinBufferSize(RATE, OUT, PCM)))
                    .build();
            track.play();
            while (!stopped && peer.live()) {
                byte[] frame = peer.take().toByteArray();
                int offset = 0;
                while (!stopped && offset < SIZE) {
                    int n = track.write(frame, offset, SIZE - offset, AudioTrack.WRITE_NON_BLOCKING);
                    if (n < 0) throw new IllegalStateException();
                    if (n == 0) Thread.sleep(8);
                    offset += n;
                }
            }
        } catch (InterruptedException ended) {
            Thread.currentThread().interrupt();
        } catch (RuntimeException e) {
            if (!stopped) fail.accept("无法播放通话，请检查音频设备");
        } finally {
            if (track != null) track.release();
        }
    }

    void stop() {
        stopped = true;
        capture.interrupt();
        output.interrupt();
        try {
            if (routeChanged) {
                if (Build.VERSION.SDK_INT >= 31) audio.clearCommunicationDevice();
                else audio.setSpeakerphoneOn(originalSpeaker);
            }
        } catch (RuntimeException ignored) {}
        try {
            if (modeChanged) audio.setMode(originalMode == AudioManager.MODE_IN_COMMUNICATION
                    ? AudioManager.MODE_NORMAL : originalMode);
        } catch (RuntimeException ignored) {}
        if (focused) audio.abandonAudioFocusRequest(focus);
    }
}
