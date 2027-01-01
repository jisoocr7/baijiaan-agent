package cn.baijiaan.dialer;

/** One owner for local attention. Stricter than the system when priority mode is active. */
final class AlertPolicy {
    static final int SOUND=1, VIBRATE=2;
    static int allow(boolean enabled,boolean normalDnd,boolean busy,int mode,
                     boolean sound,boolean volume,boolean vibration){
        if(!enabled||!normalDnd||busy||mode==0)return 0;
        return (mode==2&&volume&&sound?SOUND:0)|(vibration?VIBRATE:0);
    }
    static boolean replace(boolean hasCall,boolean nextCall){return !hasCall||nextCall;}
}
