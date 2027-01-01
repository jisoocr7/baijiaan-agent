package cn.baijiaan.dialer;

public final class AlertPolicyTest {
    public static void main(String[] args){
        for(int m=0;m<=2;m++)for(int i=0;i<64;i++){
            boolean enabled=(i&1)>0,clear=(i&2)>0,busy=(i&4)>0,sound=(i&8)>0,volume=(i&16)>0,vibrate=(i&32)>0;
            int p=AlertPolicy.allow(enabled,clear,busy,m,sound,volume,vibrate);
            if(!enabled||!clear||busy||m==0)assert p==0;
            if((p&1)!=0)assert m==2&&sound&&volume;
            if((p&2)!=0)assert m!=0&&vibrate;
        }
        assert AlertPolicy.allow(true,true,false,2,true,true,true)==3;
        assert AlertPolicy.allow(true,true,false,1,true,true,true)==2;
        assert !AlertPolicy.replace(true,false);
        assert AlertPolicy.replace(false,true);
        System.out.println("PASS 192 policy combinations, normal audio, vibration-only and call precedence");
    }
}
