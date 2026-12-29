import * as api from './baijiaanApi.js';
const storageKey='bja.demo.v1.'+new URL(api.DEFAULT_BASE_URL).origin;
const valid=s=>/^[a-f0-9]{32}$/.test(s);
let key;
export async function join(){
 const room=await api.joinDemoSession();
 if(room?.silent!==true)throw Error('silent');
 key=JSON.parse(localStorage.getItem(storageKey))?.key;
 if(!valid(key))throw Error('session');
 return room.snapshot;
}
window.addEventListener('storage',e=>{
 if(key&&e.key===storageKey&&e.newValue!==null&&JSON.parse(e.newValue)?.key!==key)location.reload();
});
function generate(){
 return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
}
export function pairing(host){
 host.insertAdjacentHTML('afterend',`<details class="panel pairing"><summary>插座配对 · 临时演示会话</summary>
 <p class="muted">仅用于静默演示。请勿在此填入比赛配对值。同一浏览器的三个页面自动配对，切换会话将刷新其他页面。跨设备或插座桥接请使用同一个临时会话。可复制本页会话给协作人员，或填入对方提供的会话。请勿填写设备密钥、真实家庭凭据或公开分享。</p>
 <div class="inline-actions"><button id="copy-pair">复制本页会话</button><button id="fresh-pair">三端切换到新会话</button></div>
 <form class="listen-row"><input aria-label="临时演示会话" type="password" placeholder="粘贴 32 位临时会话" required pattern="[a-f0-9]{32}" maxlength="32" autocomplete="off"><button type="submit">加入会话</button></form>
 <p role="status"></p></details>`);
 const box=host.nextElementSibling,form=box.querySelector('form'),input=form.querySelector('input'),status=box.querySelector('[role=status]');
 box.querySelector('#copy-pair').onclick=async()=>{
  try{await navigator.clipboard.writeText(key);status.textContent='已复制。只通过私密渠道发给协作人员。'}
  catch{status.textContent='无法复制，请允许浏览器访问剪贴板，或使用对方提供的临时会话。'}
 };
 function change(next){
  if(!valid(next)||!confirm('切换将刷新本浏览器的其他联动页面，未提交的内容会丢失。继续吗？'))return;
  if(next===key){status.textContent='已在这个会话中。';input.value='';return}
  try{localStorage.setItem(storageKey,JSON.stringify({key:next,expires:Date.now()+7200000}));input.value='';location.reload()}
  catch{status.textContent='浏览器未允许会话存储，不能切换。'}
 }
 form.onsubmit=e=>{e.preventDefault();change(input.value.trim())};
 box.querySelector('#fresh-pair').onclick=()=>change(generate());
}
