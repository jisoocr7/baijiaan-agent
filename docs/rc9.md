# 百家安 · 本地运行与成员接口

## 一、本机启动

在仓库根目录使用 Python 3.12 和 uv 执行下列命令。首次安装依赖需要联网。语音附件校验另需 ffprobe，文本、问安和协助可以单独运行。

```sh
uv run --frozen --python 3.12 python scripts/serve_rc9.py
```

1. 打开[演示台](http://127.0.0.1:18479/demo/demo.html)和[家庭看板](http://127.0.0.1:18479/demo/index.html)。在同一浏览器中选择「可疑来电」，观察家属收到的风险类型。切换到「转账风险提醒」可对比包含支付信号的场景。
2. 打开[成员联调](http://127.0.0.1:18479/lab/index.html)，点击「运行完整流程」。每轮新建静默演示家庭，模拟老人、子女和两名协助人。家属核实后结案，页面显示五项核对结果。
3. 对照[接口文档](http://127.0.0.1:18479/docs)、[模拟数据](http://127.0.0.1:18479/lab/fixtures.json)和[调用示例](../frontend/rc9-kit/examples.js)开发独立的成员页面。

脚本仅监听本机回环地址，关闭外部模型、外发通知和真实设备凭据。临时数据库随进程退出清理。跨设备测试需要另行部署同源 HTTPS/WSS 服务。

## 二、前端入口

| 目录或文件 | 功能 |
|---|---|
| [frontend/rc7](../frontend/rc7/) | 家庭看板与场景演示台。启动脚本优先使用单独提供的 frontend/staging 构建，默认使用此目录 |
| [frontend/baijiaanApi.js](../frontend/baijiaanApi.js) | 提供会话管理、成员客户端、消息、协助、语音上传与订阅方法 |
| [frontend/rc9-kit](../frontend/rc9-kit/) | 独立成员身份下的端到端调用示例 |

家庭控制台与成员客户端使用不同的权限范围。成员角色以服务器返回的 me 为准。断线后保留草稿和原请求编号，收到服务器确认后再显示送达状态。

## 三、身份与配对

所有 REST 路径省略 /api/v1。控制台持有原演示家庭配对权限，成员只领取各自的单次邀请。不要向协助人发送整户配对值。受控页面可先调用 joinDemoSession(location.origin)，或者 pairDemoSession(本户原配对值, location.origin)。联调样例每轮创建新家庭，不改变设备配对。

```js
import * as api from "./api/baijiaanApi.js";

// 仅家庭控制台，按需发放一个人的邀请
await api.joinDemoSession(location.origin);
const invitation = await api.issueMemberInvite("helper", "zhang");
// 通过私密配对页面展示 invitation.code，不写入日志、URL 或聊天记录

// 成员页面只接收自己的一次性配对码
const member = api.createMemberClient();
const me = await member.exchange(codeFromUser);
const rooms = await member.conversations();
const stop = member.watchConversations(onFrame, onStatus);
// 退出时先 stop()，再 await member.logout()
```

| REST | JavaScript | 规则 |
|---|---|---|
| POST /session/invites | issueMemberInvite(role, contact_id) | child、elder 不传联系人。helper 传 li、zhang、wang 或 chen。配对码 5 分钟有效，同人新码替换旧码 |
| POST /session/exchange | exchange(code) | 单次兑换，有效期 2 小时。成员 Bearer 凭据只保存在当前客户端内存，刷新页面需重新配对，记录按成员保留 |
| GET /session/me | me() | 返回 member_id、family_id、role、contact_id、expires_at |
| GET /session/interaction | interaction() | 老人和子女可查当前提醒、版本、播报及问安状态 |
| POST /session/logout | logout() | 204，当前会话失效 |
| DELETE /session/members/{member_id} | revokeMember(member_id) | 由控制台撤销该成员现有邀请、全部会话和订阅。重新授权须重新签发 |
| GET /contacts | contacts() | 仅子女可见。四名预置联系人代表已绑定的模拟人物，不代表实时在线 |

保留原家庭数据接口。子女可用 dashboard()、history()、weekly()。协助人不能访问整户看板、记忆、历史、主动结案或原家庭 WebSocket。只用测试家庭与合成人物。成员身份仅适用于演示家庭，真实家庭账号和联系人注册不在此版本内。

## 四、会话与语音

| REST | 成员方法 | 行为 |
|---|---|---|
| GET /conversations | conversations() | family 为母女会话，li、zhang、wang、chen 为独立联系人会话。返回 items、每会话 last_seq 与 current |
| GET /conversations/{cid}/messages | messages(cid, params) | 默认最近 50 条，升序。limit 为 1–100。after_seq 与 before_seq 互斥，可带 assist_id |
| POST /conversations/{cid}/messages | send(cid, body) | 文字去空后 1–500 字。首次 201，重试 200。普通聊天不能改变照护进度 |
| POST /conversations/{cid}/clear | clear("family", through_seq) | 仅清空调用者视图，已清空的录音不可再读取。另一方保留 |
| POST /media/audio | uploadAudio(blob, duration_ms, client_upload_id) | multipart，客户端填充 file、conversation_id、duration_ms、client_upload_id。仅 family |
| GET /media/{media_id}/content | audio(media_id) | 已发消息可见时返回 Blob，支持单段 Range。未发、已清空或无权限时不可播放 |

```js
const messageId = crypto.randomUUID();
await member.send("family", {type:"text", text:"早饭吃过了吗？",
  assist_id:null, client_message_id:messageId});
const {items,has_more,last_seq} = await member.messages("family", {after_seq:0});

// 试听、取消留在浏览器。只有确认发送之后才执行
const uploadId = crypto.randomUUID(), voiceId = crypto.randomUUID();
const clip = await member.uploadAudio(recordedBlob, durationMs, uploadId);
await member.send("family", {type:"audio", media_id:clip.media_id,
  client_message_id:voiceId, assist_id:null});
const url = URL.createObjectURL(await member.audio(clip.media_id));
const player = new Audio(url);
player.onended = player.onerror = () => URL.revokeObjectURL(url);
await player.play();
```

WebM/Opus、MP4/AAC，最多 60 秒和 10 MiB。服务端核对音频帧，单个家庭最多存放 50 MiB。建议录制接近 60 秒时预留编码尾帧。附件只允许上传者绑定到一条消息。历史补拉不自动朗读，老人主动开启后才播放新留言，紧急提醒优先。发布实例使用独立 SQLite，演示数据在最后一次签发邀请 24 小时后于清理时回收。默认单进程。重启后原凭证失效，未结束的协助标为 interrupted，不能视为已核实。临时联调脚本每次启动独立。

## 五、同一事件下换人

完整调用见 examples.js。alert_id 是家庭事件，assist_id 是一次协助，conversation_id 是固定会话。子女先取 interaction().active_alert。初次邀请用家庭事件 version，操作和转派用对应协助 version，结案重新读取家庭事件 version。每次操作生成独立的 client_action_id。

| REST | 成员方法 | 说明 |
|---|---|---|
| POST /alerts/{id}/assists | startAssist(id, body) | 子女传 contact_id、expected_version、client_action_id。每个事件同时只有一次活动协助 |
| POST /assists/{aid}/handoff | handoff(aid, body) | 原请求仍有效时改请他人。参数同上，可带 reason。返回 previous、current。旧请求为 reassigned |
| POST /assists/{aid}/actions | assistAction(aid, body) | action 和版本、请求编号。到场反馈另传 result 和可选 note |
| GET /assists/{aid} | assist(aid) | 仅参与者可见本次进度与消息 |
| GET /conversations/{cid}/assists | archive(cid, cursor) | 按联系人倒序分页，next_cursor 为空时结束 |
| GET /alerts/{id}/detail | detail(id) | 仅家属可看时间线、历次协助及结果 |
| POST /alerts/{id}/child-action | childAction(id, body)、confirmResolution(id, outcome, version, opId) | 家属接手、回拨未接、接通待核实、最终核实 |

- 李阿姨已经拒绝时保留 declined，用新的 startAssist 邀请张叔叔。尚在等待时才需要 handoff，原联系人看不到新联系人信息。remind_at 为建议换人时间，超时不代表拒绝。
- helper 先 neighbor_accepted，再 neighbor_arrived，然后 submit_feedback。反馈值为 person_ok、no_response、need_contact。收到反馈仍须家属核实。接单前或途中可 neighbor_unavailable。家属 cancel_assist 只结束本次协助。
- 双方 report_emergency 触发独立紧急提醒。普通协助仅限晨间未回应。家属可用 take_over、callback_no_answer、callback_connected，最后确认 safe、handled 或 professional。紧急和反诈不能用 safe 结案。
- 联络电话可用前端已有的 tel 链接与本机设置。唤起拨号器不能当作已接通，回拨结果由家属记录。常规消息和原声不推送到飞书。

## 六、问安、对话与订阅

| 场景 | 调用 |
|---|---|
| 日常对话 | POST /assistant/turns，turn({client_turn_id,input_type:"text",text})。下轮带 thread_id，语音识别结果用 speech_text |
| 有问安 | POST /alerts/{id}/elder-reply，elderReply(id,{client_reply_id,reply_text,utterance_id,channel:"web_sim"})。只交本人原话，使用当前事件编号 |
| 紧急求助 | POST /events，sendSOS()。明确求助不等待模型。普通对话返回 requires_confirmation 为真时先确认，再调用求助 |
| 实时连接 | /ws/conversations。客户端连接后第一帧提交成员凭据。仅同源，禁止凭据进入查询串 |

使用服务端 deadline 与 interaction.awaiting_reply。加速等待依次 30、15、45 秒，普通等待 5、3、15 分钟。停止监听后不能把旧答案提交给新问安。小安日常对话仅返回文字，使用浏览器播报。无模型时保留时钟、日期、重听、求助和确定性回复。

watchConversations(onFrame, onStatus, {family:最后已收序号}) 返回停止函数。新消息为 message_created，状态为 assist_updated、assist_closed、alert_updated。初始化和重连按序号补拉，最后给出 snapshot。补拉帧有 replay 标记，不能再次朗读。用 message_id 合并 HTTP 与推送，同一协助只接受更新版本。未经授权的连接停止重试。切换成员时清空视图、播放队列和本地游标。

401 重新配对，403 停止无权限操作，404 核对对象，409 重新读取状态并保留草稿，413 或 415 重新录制，422 检查字段。断线、429 或服务异常不能显示已送达。重试沿用同一请求编号与原内容。旧接口还须判断业务 ok。联调完成后可通过控制台 resetDemo(location.origin) 清空本户演示记录并使成员重新配对。
