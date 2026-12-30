(() => {
 'use strict';
 const permission = 'bja14.week', counts = permission + '.counts';
 const labels = ['主动问安', '确认平安', '请求协助'];
 const allowed = () => localStorage.getItem(permission) === 'yes';
 const day = date => [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(n => String(n).padStart(2, '0')).join('-');
 let midnight;
 // Only calendar dates and three aggregate counters survive a reload.
 function read() {
   const today = new Date();
   const dates = Array.from({length:7}, (_,i) => day(new Date(today.getFullYear(), today.getMonth(), today.getDate() - 6 + i)));
   const raw = localStorage.getItem(counts);
   let stored;
   try { stored = JSON.parse(raw) } catch { stored = null }
   const rows = {};
   for (const d of dates) {
     const row = stored?.[d];
     if (Array.isArray(row) && row.length === labels.length && row.every(n => Number.isSafeInteger(n) && n >= 0) && row.some(Boolean)) rows[d] = row;
   }
   if (raw && raw !== JSON.stringify(rows)) save(rows);
   return {dates, rows};
 }
 function save(rows) {
   if (Object.keys(rows).length && allowed()) localStorage.setItem(counts, JSON.stringify(rows));
   else localStorage.removeItem(counts);
 }
 // Called on the successful writer only. Scene presets, replay and render do not count.
 function track(id, next) {
   try {
     if (!allowed()) return;
     let index;
     if (['new','remote11','radar11'].includes(id) && next.phase === 'ask') index = 0;
     else if (['reply','safe'].includes(id) && next.phase === 'done' && next.outcome === 'safe') index = 1;
     else if (id === 'invite' && next.visit === 'requested') index = 2;
     else return;
     const {dates,rows} = read();
     const row = rows[dates[6]] ??= [0,0,0];
     row[index]++;
     save(rows);
   } catch { /* The optional report must never interrupt a safety action. */ }
 }
 function clear() {
   try { localStorage.removeItem(counts) } catch { /* storage unavailable */ }
   refresh();
 }
 function refresh() {
   const host = location.hash === '#child' && document.querySelector('#view8 .left84 .paper84');
   let report = document.getElementById('week14');
   let note, data, unavailable = false;
   try {
     if (allowed()) data = read();
     else localStorage.removeItem(counts);
   } catch { unavailable = true }
   if (!host) { report?.remove(); return }
   if (!report) {
     report = document.createElement('details');
     report.id = 'week14';
     report.innerHTML = '<summary><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M4 10h16m-12 5 3 3 5-5"/></svg><strong>平安周报</strong><span></span></summary><div class="report14"></div>';
     host.append(report);
   }
   const body = report.querySelector('.report14');
   if (!data) {
     report.querySelector('summary span').textContent = unavailable ? '暂不可用' : '待授权';
     body.textContent = unavailable ? '本机存储不可用，周报已暂停。' : '请妈妈在老人端的“语音与隐私”中开启“平安周报”。授权后才开始统计。';
     return;
   }
   const {dates,rows} = data;
   const days = Object.values(rows);
   const dateLabel = d => d.slice(5).replace('-', '/');
   report.querySelector('summary span').textContent = dateLabel(dates[0]) + ' – ' + dateLabel(dates[6]);
   note = days.length ? '本机演示 · 近 7 日有 ' + days.length + ' 天记录' : '本机演示 · 近 7 日暂无记录';
   const totals = labels.map((label, i) => '<div><dt>' + label + '</dt><dd>' + days.reduce((sum, row) => sum + row[i],0) + '<small> 次</small></dd></div>').join('');
   body.innerHTML = '<p>' + note + '</p>' + (days.length ? '<dl>' + totals + '</dl>' : '<p>有问安、平安确认或协助请求后，这里会显示次数。</p>') +
      '<p>这周，给妈妈打个电话聊聊吧。</p><button type="button" class="phone14">给妈妈打电话</button>' +
      (days.length ? '<button type="button" class="erase14">清除周报记录</button>' : '');
   body.querySelector('.phone14').onclick = () => document.getElementById('dial84')?.click();
   const erase = body.querySelector('.erase14');
   if (erase) erase.onclick = () => {
     const prompt = document.createElement('div');
     prompt.className = 'confirm14';
     prompt.innerHTML = '<p>清除本机近 7 日的周报记录？</p><button type="button">取消</button><button type="button">确认清除</button>';
     erase.replaceWith(prompt);
     prompt.querySelector('button').onclick = () => { prompt.replaceWith(erase); erase.focus() };
     prompt.querySelector('button:last-child').onclick = () => { clear(); report.querySelector('summary').focus() };
     prompt.querySelector('button').focus();
   };
 }
 function mount() {
   clearTimeout(midnight);
   const d = new Date();
   midnight = setTimeout(mount, new Date(d.getFullYear(), d.getMonth(), d.getDate()+1) - d + 100);
   refresh();
 }
 window.addEventListener('storage', e => {
   if (e.key === permission || e.key === counts || e.key === null) refresh();
 });
 document.addEventListener('visibilitychange', () => { if (!document.hidden) mount() });
 window.Week14 = {mount, track, clear};
})();
