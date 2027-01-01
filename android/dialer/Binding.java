package cn.baijiaan.dialer;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import java.nio.charset.StandardCharsets;

/** Store only a locally sealed invitation. No phone numbers or voice data. */
final class Binding {
    private static final String NAME="family3";
    private static KeyStore store() throws Exception {
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);return ks;
    }
    static void clear(Context c){
        c.getSharedPreferences(NAME,0).edit().clear().commit();
        try{store().deleteEntry(NAME);}catch(Exception ignored){}
    }
    static void save(Context c,String link) throws Exception{
        clear(c);
        KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(NAME,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,gen.generateKey());
        byte[] data=cipher.doFinal(link.getBytes(StandardCharsets.UTF_8));
        if(!c.getSharedPreferences(NAME,0).edit()
                .putString("iv",Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP))
                .putString("data",Base64.encodeToString(data,Base64.NO_WRAP)).commit())
            throw new java.io.IOException();
    }
    static String load(Context c,boolean usb){
        android.content.SharedPreferences p=c.getSharedPreferences(NAME,0);
        if(!p.contains("data"))return "";
        try{
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,store().getKey(NAME,null),
                new GCMParameterSpec(128,Base64.decode(p.getString("iv",""),0)));
            return Net.normalize(new String(cipher.doFinal(Base64.decode(p.getString("data",""),0)),
                StandardCharsets.UTF_8),usb);
        }catch(Exception e){clear(c);return "";}
    }
}
