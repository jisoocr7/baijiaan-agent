// Adapter for a local voice gateway. No audio capture, ASR or device firmware here.
import * as api from "../../frontend/baijiaanApi.js";

export async function connectXiaozhi({key, play, onState, onError, baseUrl = api.DEFAULT_BASE_URL}) {
  if (typeof play !== "function" || typeof onError !== "function") throw Error("需要播报和错误回调");
  api.useDemoSession(key);
  const headers = {"Content-Type":"application/json","X-BaiJiaAn-Demo":key};
  async function post(path, body) {
    const response = await fetch(baseUrl + "/api/v1/" + path, {
      method:"POST", headers, body:JSON.stringify(body), redirect:"error", signal:AbortSignal.timeout(12000)
    });
    if (!response.ok) throw Error("HTTP " + response.status);
    return response.json();
  }
  if ((await post("demo/session", {})).silent !== true) throw Error("未确认静默会话");
  let view, closed=false, busy=false;
  const stop=api.watchDemo((frame, next)=>{
    if (!next) return;
    view=next;
    onState?.(view);
  }, {baseUrl, onVoice(text, state) {
    Promise.resolve().then(()=>play(text, state)).catch(onError);
  }, onStatus(status) {
    if (status!=="online") view=undefined;
    if (status==="unauthorized") onError(Error("会话失效"));
  }});
  return {
    async reply(alertId, text) {
      if (closed || busy || !alertId || alertId!==view?.alert_id || !view.awaiting_reply)
        throw Error("请核对当前问安编号与等待状态");
      if (typeof text!=="string" || !text.trim() || text.length>1024) throw Error("无效识别结果");
      busy=true;
      try {
        return await post("alerts/"+encodeURIComponent(alertId)+"/elder-reply",
          {channel:"xiaozhi_voice",reply_text:text.trim()});
      } finally { busy=false; }
    },
    async sos() {
      if (closed) throw Error("网关已关闭");
      return post("events",{user_id:"elder_001",source:"xiaozhi_voice",type:"voice_sos",
        sensitivity:"high",payload:{is_real_hardware:false}});
    },
    close() { closed=true; stop(); }
  };
}
