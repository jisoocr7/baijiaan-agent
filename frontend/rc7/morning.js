/* The walkthrough owns an in-memory, disposable demo family. It cannot join an operator's room. */
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const offline = location.protocol === 'file:';
  const art = {
    home:'早晨，王奶奶还在休息', call:'床头的手机正在响', son:'异地的儿子查看手机提醒', visit:'邻居上门看望王奶奶'
  };
  const paths = {
    start:'M4 12h16m-7-7 7 7-7 7', safe:'M4 12l5 5L20 6',
    sos:'M12 8v5m0 4v.2 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
  };
  // Clock labels belong to the preliminary presentation's example, never to a real incident.
  const pages = {
    intro: ['07:10','王奶奶家','今天早上，\n水壶还没动静。','王奶奶平时六点五十就开始烧水。今天晚了二十分钟，小安会怎么做？','home',
      [['start','开始体验']]],
    ask: ['07:10','小安问候王奶奶','王奶奶，早上好。\n今儿感觉咋样？','','home',
      [['safe','我没事','safe'],['sos','我需要帮助','sos'],['miss','如果奶奶没回应呢？','link']]],
    safe: ['07:10','家人看到的消息','妈妈报平安了。','妈妈说“我没事”。这次问安到这里就结束了，不用再打电话。','home',
      [['miss','再看看没回应时怎么办']]],
    missed: ['07:18','儿子的手机','妈妈还没接电话。','小安问过一次，又试着打了电话。现在轮到你联系妈妈了。','son',
      [['take','我来联系妈妈']]],
    callback: ['07:18','家属回拨','打通了吗？','请按这次模拟通话的结果选择。','son',
      [['confirm','接通了，妈妈没事','safe'],['unanswered','没接听','alt']]],
    unanswered: ['07:18','家属回拨','妈妈没接听。','附近的张婶可以帮忙去看看。','son',
      [['neighbor','请张婶去看看'],['confirm','妈妈回电说没事','alt']]],
    requested: ['07:18','邻居协助','正在等张婶回信。','还没有核实妈妈的情况，提醒继续保留。','son',
      [['accepted','模拟张婶答应去看看']]],
    accepted: ['07:18','邻居协助','张婶正往家里赶。','等她见到妈妈，再确认情况。','son',
      [['arrived','模拟张婶到家']]],
    arrived: ['07:33','邻居协助','张婶到家了。','见到妈妈以后，还得问一句，确认她是否需要帮忙。','visit',
      [['checked','张婶确认妈妈平安','safe'],['danger','发现危险','sos']]],
    confirmed: ['07:18','家属回拨','已确认妈妈平安。','电话里问清了情况，这次提醒结束了。','son',
      [['start','换个回答试试']]],
    checked: ['07:33','家属收到回信','妈妈平安。','张婶见到了妈妈，确认她没事。这次提醒结束了。','visit',
      [['start','换个回答试试']]],
    urgent: ['07:10','家人收到紧急提醒','妈妈在求助。','这次直接提醒家人，不再等待普通问安的回复。','son',
      [['takeUrgent','我来处理','sos']]],
    helping: ['07:10','家属接手','你已接手。','情况还没有核实，紧急提醒仍然保留。','son',
      [['handoff','模拟专业人员接手']]],
    handed: ['07:10','家属确认','专业人员已接手。','这次记录为专业人员接手，不会自动写成平安。','son',
      [['start','换个回答试试']]]
  };
  let api, alertId, state, busy=false, timeline=[], urgentAtVisit=false, pageNumber=0;
  if (offline) {
    $('#kind').textContent='离线模拟';
    $('.more').hidden=true;
    $('.brand').href='#';
  }
  function line(clock, words) {
    const li=document.createElement('li'), b=document.createElement('b'), span=document.createElement('span');
    b.textContent=clock;span.textContent=words;li.append(b,span);$('#events ol').append(li);
  }
  function render(next) {
    ++pageNumber;
    state=next;
    const [time,who,title,copy,frame,choices]=pages[next];
    const danger=['urgent','helping','handed'].includes(state);
    const tone=['safe','checked','confirmed'].includes(state)?'safe':danger&&next!=='handed'?'sos':'';
    document.body.dataset.page=next;document.body.dataset.tone=tone;
    $('#picture').dataset.frame=frame;$('#picture').setAttribute('aria-label',art[frame]);
    $('#clock').textContent=danger&&urgentAtVisit?'07:33':time;
    $('#where').textContent=who;
    $('#title').innerText=next==='urgent'&&urgentAtVisit?'张婶发现了危险。':title;
    $('#copy').textContent=copy;$('#copy').hidden=!copy;
    $('#mascot').hidden=next!=='ask';
    $('#notice').textContent='';$('#notice').className='';
    $('#choices').replaceChildren();
    for (const [action,label,type=''] of choices) {
      const b=document.createElement('button');
      b.type='button';b.dataset.action=action;b.className='choice '+type;b.textContent=label;
      if (paths[action]) b.insertAdjacentHTML(action==='start'?'beforeend':'afterbegin',
        '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.2" fill="none"><path d="'+paths[action]+'"/></svg>');
      $('#choices').append(b);
    }
    $('#events').open=false;$('#events').hidden=!timeline.length;
    $('#events ol').replaceChildren();
    for (const item of timeline) line(...item);
    $('#events summary').textContent=offline?'查看经过':'查看经过和系统记录';
    $('#restart').hidden=next==='intro';
    if (pageNumber>1) { $('#title').focus({preventScroll:true});window.scrollTo(0,0); }
  }
  function verify(test) { if (!test) throw Error('unconfirmed'); }
  async function freshFamily() {
    if (offline) return;
    api=await import('./api/baijiaanApi.js');
    // No shared browser storage, copied keys, real hardware or operator authorization.
    const bytes=crypto.getRandomValues(new Uint8Array(16));
    api.useDemoSession(Array.from(bytes,v=>v.toString(16).padStart(2,'0')).join(''));
    const room=await api.getDemoSession();
    verify(room.silent===true && room.competition?.enabled===false && room.snapshot?.active_alert===null);
  }
  async function advance(action) {
    if (action==='start'||action==='reset') {
      alertId=null;timeline=[];urgentAtVisit=false;
      return action==='reset'?'intro':'ask';
    }
    if (['miss','safe','sos'].includes(action)) {
      await freshFamily();
      const history=[['06:50','平时开始烧水的时间'],['07:10','今天还没有用电记录，小安先问候本人']];
      if (action==='safe') {
        if (!offline) {
          const a=(await api.startInteractive(false)).active_alert;
          verify(a?.alert_id && a.status==='WAITING_ELDER_REPLY' && a.simulated);
          const r=await api.sendElderReply(a.alert_id,'我没事');
          verify(r.ok && r.is_safe && r.alert?.alert_id===a.alert_id && r.alert.resolved && r.alert.status==='RESOLVED_BY_ELDER');
          alertId=a.alert_id;
        }
        timeline=[...history,['07:10','本人已确认平安，停止升级']];
        return 'safe';
      }
      if (action==='sos') {
        if (!offline) {
          const a=(await api.sendSOS()).active_alert;
          verify(a?.alert_id && a.category==='sos' && a.level===4 && !a.resolved);
          alertId=a.alert_id;
        }
        timeline=[...history,['07:10','本人求助，直接进入紧急处理']];
        return 'urgent';
      }
      if (!offline) {
        const a=(await api.triggerScenario('morning_anomaly_no_reply')).active_alert;
        verify(a?.alert_id && a.status==='WAITING_CHILD_CONFIRM' && a.level===3 && a.simulated && !a.resolved);
        alertId=a.alert_id;
      }
      timeline=[...history,['07:15','问安没回应，模拟电话确认'],['07:18','未接听，提醒家属']];
      return 'missed';
    }
    const [operation,next,caption,matches,outcome]={
      take:['take_over','callback','家属接手',a=>a.owner==='family'],
      unanswered:['callback_no_answer','unanswered','家属回拨未接听',a=>a.handling==='callback_no_answer'],
      confirm:['confirm_resolution','confirmed','家属通话确认平安',a=>a.resolved&&a.outcome==='safe','safe'],
      neighbor:['request_neighbor_visit','requested','请张婶协助',a=>a.visit==='requested'&&!a.resolved],
      accepted:['neighbor_accepted','accepted','张婶已经答应',a=>a.visit==='accepted'&&!a.resolved],
      arrived:['neighbor_arrived','arrived','张婶到场，等待核实',a=>a.visit==='arrived'&&!a.resolved],
      checked:['confirm_resolution','checked','家属记录核实结果',a=>a.resolved&&a.outcome==='safe','safe'],
      danger:['report_emergency','urgent','发现危险，升级为紧急提醒',a=>a.level===4&&!a.resolved],
      takeUrgent:['take_over','helping','家属接手，等待核实',a=>a.owner==='family'&&!a.resolved],
      handoff:['confirm_resolution','handed','记录专业人员接手',a=>a.resolved&&a.outcome==='professional','professional']
    }[action];
    if (!offline) {
      const r=outcome?await api.confirmResolution(alertId,outcome):await api.sendChildAction(alertId,operation);
      verify(r.ok&&r.alert?.alert_id&&(action==='danger'||r.alert.alert_id===alertId)&&matches(r.alert));
      alertId=r.alert.alert_id;
    }
    if (action==='danger') urgentAtVisit=true;
    timeline.push([urgentAtVisit?'07:33':pages[next][0],caption]);
    return next;
  }
  async function run(action) {
    if (busy) return;
    busy=true;
    document.querySelectorAll('button').forEach(el=>el.disabled=true);
    const note=$('#notice');
    note.className='';note.textContent='';let timer;
    const slow=setTimeout(()=>note.textContent='正在等系统回复…',320);
    try {
      const next=await Promise.race([advance(action),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('timeout')),35000)})]);
      render(next);
    } catch (e) {
      note.className='error';
      note.textContent=/429/.test(e.message)?'当前体验次数较多，请稍后重试。':'没能确认结果，请重新开始，或先看离线示例。';
      $('#choices').replaceChildren();
      const reload=document.createElement('a');reload.textContent='重新开始';reload.href='judge.html';reload.className='choice';
      const file=document.createElement('a');file.textContent='看离线示例';file.href='demo.html?mode=offline';file.className='choice link';
      $('#choices').append(reload,file);
      $('#restart').hidden=true;
    } finally {
      clearTimeout(slow);clearTimeout(timer);busy=false;
      document.querySelectorAll('button').forEach(el=>el.disabled=false);
    }
  }
  $('#choices').onclick=e=>{const b=e.target.closest('button');if(b)run(b.dataset.action)};
  $('#restart').onclick=()=>run('reset');
  $('.brand').onclick=e=>{if (!$('#notice').classList.contains('error')) {e.preventDefault();run('reset')}};
  $('#events').ontoggle=async()=>{
    const list=$('#events ol'), p=pageNumber;
    if (offline || !alertId || !$('#events').open || list.dataset.loaded===String(p)) return;
    list.dataset.loaded=String(p);
    try {
      const r=await api.getDemoTrace(alertId);
      if (pageNumber!==p) return;
      verify(r.alert_id===alertId && r.steps?.length);
      const steps=r.steps;
      const n=steps.filter(x=>x.source==='workflow').length;
      const bypass=steps.some(x=>x.route==='urgent_bypass_llm'&&x.llm_tokens===0);
      if (n) line('记录','openJiuwen 工作流执行 '+n+' 步');
      if (bypass) line('记录','紧急直达，未调用大模型');
      if (!n&&!bypass) line('记录','本次事件有 '+steps.length+' 条处理记录');
    } catch {if (pageNumber===p) line('记录','暂时无法读取后台记录')}
  };
  render('intro');
})();
