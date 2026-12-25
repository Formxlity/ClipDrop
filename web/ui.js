"use strict";
const $ = id => document.getElementById(id);
let token = location.hash.slice(1), timer, closed = false, pending = false, sending = false;
let revision=-1, records=[], onlyStars=false, recorder=null, recordingTimeout, voiceBusy=false;
if (useChinese) {
  token = token.slice(3);
  document.documentElement.lang = "zh-CN";
  $("language").value = "zh-CN";
  const labels = {
    "ClipDrop · Shared clipboard": "ClipDrop · 共享剪贴板",
    "Connecting": "连接中",
    "Connecting to your PC": "正在连接电脑",
    "Keep this page open": "请保持此页面打开",
    "Manual": "手动分享",
    "Disconnect": "断开连接",
    "Input method": "输入方式",
    "Text": "剪贴板",
    "Scan": "扫码",
    "Voice": "语音",
    "History": "历史",
    "From PC": "电脑发来的文字",
    "Waiting for your PC…": "等待电脑分享…",
    "Copy to phone": "复制到手机",
    "Open link ↗": "打开网址 ↗",
    "To PC": "发给电脑",
    "Paste or type text here": "轻点这里，粘贴或输入文字",
    "Send to PC": "发送到电脑",
    "Scan codes": "手机扫码枪",
    "Frame one barcode or QR code": "对准一个条码或二维码",
    "Photos stay on your phone": "手机本地识别，照片不会传给电脑",
    "Take photo": "拍照扫码",
    "Pick photos": "从相册选",
    "Supports QR, EAN, Code 128 and more": "支持 QR、EAN、Code 128 等常见格式",
    "Scanned codes": "扫码清单",
    "One code per line. Edit or add codes here.": "每条一行，可修改或补录",
    "0 rows": "0 条",
    "Undo last": "撤销最后一条",
    "Send column to PC": "整列发送到电脑",
    "Format the Excel column as Text before pasting to keep leading zeros.": "在 Excel 中先把目标列设为文本，再粘贴，可保留条码开头的 0。",
    "Voice input": "语音输入",
    "Dictate with keyboard": "用手机输入法听写",
    "Tap the mic on your keyboard, then check the text before sending. Your keyboard may use a cloud service.": "点键盘上的麦克风说话，检查文字后发送。输入法可能使用自己的云服务。",
    "Voice draft": "语音草稿",
    "Review your transcript or type here": "说话后在这里校对或输入文字",
    "Send text to PC": "发送文字到电脑",
    "Offline on PC": "用电脑离线转写",
    "Speech language": "识别语言",
    "Mandarin": "普通话",
    "Choose up to 20 seconds of audio for Windows to transcribe. Audio travels over unencrypted HTTP. Use a trusted network only.": "选择 20 秒内的短录音，电脑用 Windows 语音引擎识别。录音通过局域网 HTTP 明文发送，仅限可信网络使用。",
    "Record": "录音",
    "Pick audio": "选择音频",
    "If recording is unavailable, use your phone’s recorder first.": "设备不支持网页录音时，可用系统录音机录制。",
    "30 items · Cleared on disconnect": "最多 30 条 · 断开清空",
    "Search shared text": "搜索已分享的文字",
    "Search history": "搜索历史",
    "Starred only": "只看收藏",
    "Clear both": "清空两端",
    "Local network · Unencrypted HTTP": "同一局域网 · HTTP 明文传输",
    "Never share passwords, login codes or sensitive content": "请勿分享密码、验证码或其他敏感内容",
    "Session": "本次共享"
  };
  const translate = text => Object.prototype.hasOwnProperty.call(labels, text.trim())
    ? text.replace(text.trim(), labels[text.trim()]) : text;
  // Translate static labels before pairing. Never translate shared user text.
  const nodes = document.createTreeWalker(document, NodeFilter.SHOW_TEXT);
  while (nodes.nextNode()) nodes.currentNode.data = translate(nodes.currentNode.data);
  for (const el of document.querySelectorAll("[placeholder], [aria-label]")) {
    for (const attr of ["placeholder", "aria-label"]) {
      if (el.hasAttribute(attr)) el.setAttribute(attr, translate(el.getAttribute(attr)));
    }
  }
}
history.replaceState(null, "", "/");
function message(text) {
  $("notice").textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => $("notice").textContent = "", 3800);
}
function end(text) {
  closed=true; token="";
  $("workspace").hidden=true; $("pair").hidden=false;
  $("badge").textContent=tr("Offline", "未连接"); $("badge").className="";
  $("title").textContent=text; $("tip").textContent=tr("Show a new QR code on your PC and scan again.", "请在电脑重新开启配对，再扫码连接。");
  $("incoming").value=$("outgoing").value=$("code").textContent="";
  $("transcript").value=$("codes").value=$("search").value="";
  $("visit").textContent="";
  $("visit").removeAttribute("href");
  records=[]; $("records").replaceChildren();
  if(recorder && recorder.state==="recording")recorder.stop();
  message("");
}
async function request(action, data={}) {
  const ctl = new AbortController(), timeout = setTimeout(()=>ctl.abort(),4000);
  try {
    const r=await fetch("/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-Clip":token},
      body:JSON.stringify({...data,revision}),cache:"no-store",signal:ctl.signal});
    if (r.status===403) { end(tr("Session expired", "连接已失效")); throw Error("expired"); }
    if (!r.ok) throw Error("request");
    return await r.json();
  } finally { clearTimeout(timeout); }
}
function refresh(s) {
  if(closed || !s.approved) return;
  if(s.revision<revision)return;
  if(s.history && s.revision!==revision){
    revision=s.revision;records=s.history;renderRecords();
  }
  $("pair").hidden=true; $("workspace").hidden=false;
  $("badge").textContent=tr("Connected", "已连接"); $("badge").className="on";
  const left=s.receive||s.live;
  $("mode").textContent=left ? (s.receive?tr("Receive only", "电脑只接收"):tr("Two-way sync", "双向同步中"))+" · "+Math.floor(left/60)+":"+String(left%60).padStart(2,"0") : tr("Manual · Try Receive only on PC", "手动分享 · 电脑可选「只接收手机输入」");
  if($("incoming").value!==s.pc.replace(/\r\n/g,"\n")) $("incoming").value=s.pc;
  $("copy").disabled=!s.pc;
  $("visit").hidden=true;$("visit").removeAttribute("href");
  if(/^https?:\/\/\S+$/i.test(s.pc.trim())){
    try{
      const url=new URL(s.pc.trim());
      if(!url.username && !url.password){
        $("visit").href=url.href;$("visit").textContent=tr("Open ", "打开 ")+url.hostname+" ↗";$("visit").hidden=false;
      }
    }catch{}
  }
}
let failures=0;
async function poll() {
  if(closed || pending || document.hidden) return;
  pending=true;
  try {
    const state=await request("poll");
    failures=0;
    if(!closed && !state.approved) $("badge").textContent=tr("Check code", "等待确认");
    refresh(state);
  } catch {
    if(!closed) {
      $("badge").textContent=tr("Reconnecting", "正在重连"); $("badge").className="";
      if(++failures>=4) end(tr("Lost connection to your PC", "与电脑的连接已断开"));
    }
  } finally { pending=false; }
}
async function copyField(field){
  try {
    if(navigator.clipboard && isSecureContext) await navigator.clipboard.writeText(field.value);
    else {
      field.focus(); field.select(); field.setSelectionRange(0,field.value.length);
      if(!document.execCommand("copy")) throw Error();
    }
    message(tr("Copied. Switch apps to paste.", "已复制，可切到其他应用粘贴"));
  } catch { field.focus(); field.select(); message(tr("Copy blocked. Touch and hold the text, then choose Copy.", "浏览器限制复制，请长按文字选择「复制」")); }
}
$("copy").onclick=()=>copyField($("incoming"));
function count() {
  const t=$("outgoing").value, n=new TextEncoder().encode(t).length;
  $("size").textContent=(n?(n/1024).toFixed(2):0)+" / 16 KB";
  $("send").disabled=sending || !t.trim() || n>16384;
}
$("outgoing").oninput=count;
async function share(field,kind){
  if(sending || closed) return;
  const raw=field.value;
  const text=kind==="scan"?scanColumn(raw):raw;
  if(!text.trim() || new TextEncoder().encode(text).length>16384) return message(tr("Split the text into messages of up to 16 KB each.", "每条文字最多 16 KB，请分段发送"));
  sending=true; count(); updateInput();
  try {
    const state=await request("send",{text,kind});
    if(!closed) {
      if(field.value===raw) field.value="";
      refresh(state);
      message(state.live || state.receive ? tr("Sent. Check your PC clipboard.", "已发给电脑，请检查电脑剪贴板") : tr("Sent. Click Copy to PC on your computer.", "已发送，在电脑点「复制到电脑」"));
    }
  } catch { if(!closed) message(tr("Could not confirm delivery. Check the connection.", "未能确认发送，请检查连接")); }
  finally {sending=false; count();updateInput();}
}
$("send").onclick=()=>share($("outgoing"),"text");
$("bye").onclick=async()=>{try{await request("bye");}catch{}finally{end(tr("Disconnected", "已断开连接"));}};
async function start() {
  if(!token) return end(tr("New QR code required", "需要新的配对码"));
  try {
    const result=await request("join");
    token=result.token;
    $("title").textContent=tr("Compare the codes", "核对两端配对码");
    $("code").textContent=result.code.slice(0,3)+" "+result.code.slice(3);
    $("tip").textContent=tr("If they match, click Allow connection on your PC.", "数字一致后，在电脑上点「允许连接」");
    $("badge").textContent=tr("Check code", "等待确认");
    document.addEventListener("visibilitychange",()=>{
      if(closed) return;
      if(document.hidden) request("away").catch(()=>{});
      else poll();
    });
    setInterval(poll,1000); poll();
  } catch { if(!closed) end(tr("Pairing failed", "无法配对")); }
}

function updateInput(){
  const column=scanColumn($("codes").value);
  const n=column ? column.split("\n").length:0;
  $("quantity").textContent=n+tr(n === 1 ? " row" : " rows", " 条");
  $("sendCodes").disabled=!n || sending;
  $("sendVoice").disabled=!$("transcript").value.trim() || sending || voiceBusy;
}
for(const tab of document.querySelectorAll("[data-page]")){
  tab.onclick=()=>{
    for(const other of document.querySelectorAll("[data-page]")){
      $(other.dataset.page+"-page").hidden=other!==tab;
      other.classList.toggle("active",other===tab);
    }
    if(recorder?.state==="recording")recorder.stop();
  };
}
function renderRecords(){
  const root=$("records");root.replaceChildren();
  $("total").textContent=records.length;
  $("favorites").textContent=onlyStars?tr("Show all", "显示全部"):tr("Starred only", "只看收藏");
  const q=$("search").value.toLowerCase();
  const visible=records.filter(r=>(!onlyStars||r.star)&&r.text.toLowerCase().includes(q)).sort((a,b)=>Number(b.star)-Number(a.star));
  if(!visible.length)root.textContent=records.length?tr("No matching items", "没有匹配的记录"):tr("Your first shared item will appear here.", "分享第一条内容后会出现在这里");
  for(const r of visible){
    const item=document.createElement("article"),bar=document.createElement("div"),label=document.createElement("small");
    const content=document.createElement("textarea");
    bar.className="sub";content.readOnly=true;content.value=r.text;
    const source=({scan:tr("Scan", "扫码"),voice:tr("Voice", "语音")})[r.kind]||(r.source==="pc"?tr("PC", "电脑"):tr("Phone", "手机"));
    label.textContent=source+" · "+r.time;
    content.setAttribute("aria-label",label.textContent);
    bar.append(label);
    const button=(title,callback)=>{
      const b=document.createElement("button");
      b.textContent=title;b.onclick=callback;bar.append(b);return b;
    };
    const star=button(r.star?tr("★ Starred", "★ 已收藏"):tr("☆ Star", "☆ 收藏"),()=>edit("star",r.id,!r.star));
    if(r.star)star.className="starred";
    button(tr("Copy", "复制"),()=>copyField(content));
    button(tr("Delete", "删除"),()=>edit("delete",r.id));
    item.append(bar,content);root.append(item);
  }
}
async function edit(action,id,star){
  if(action==="clear"&&!confirm(tr("Clear history and stars on both devices? System clipboards will keep their contents.", "清空两端的共享记录和收藏？系统剪贴板不受影响。")))return;
  try{refresh(await request(action,{id,star}));}
  catch{if(!closed)message(action==="star"?tr("Check your connection or remove a star. You can star up to 10 items.", "最多收藏 10 条，请检查连接或取消其他收藏"):tr("History changed. Try again.", "记录已改变，请稍后再试"));}
}
$("search").oninput=renderRecords;
$("favorites").onclick=()=>{onlyStars=!onlyStars;renderRecords();};
$("clear").onclick=()=>edit("clear");

$("select").onclick=()=>$("photos").click();
$("capture").onclick=()=>$("camera").click();
$("codes").oninput=$("transcript").oninput=updateInput;
$("sendCodes").onclick=()=>share($("codes"),"scan");
$("sendVoice").onclick=()=>share($("transcript"),"voice");
$("undo").onclick=()=>{
  const rows=$("codes").value.trimEnd().split("\n");
  rows.pop();$("codes").value=rows.join("\n");updateInput();
};
for(const id of ["photos","camera"]){
  $(id).onchange=async e=>{
    const batch=Array.from(e.target.files);e.target.value="";
    if(!batch.length || closed)return;
    if(batch.length>30){message(tr("Choose up to 30 photos at a time.", "每批最多选择 30 张图片"));return;}
    let successes=0;
    $("capture").disabled=$("select").disabled=true;
    for(const [idx,file] of batch.entries()){
      $("scanStatus").textContent=tr("Scanning on phone ", "正在手机上识别 ")+(idx+1)+" / "+batch.length;
      try{
        const text=(await decodePhoto(file)).trim().replace(/[\r\n\t]+/g," ");
        if(closed)return;
        if(!text || /^http:\/\/\d+(?:\.\d+){3}:\d+\/#[\w-]{32}$/.test(text))continue;
        const field=$("codes");
        field.value=(field.value.trimEnd()?field.value.trimEnd()+"\n":"")+text;
        field.scrollTop=field.scrollHeight;
        successes++;updateInput();
      }catch{}
    }
    $("capture").disabled=$("select").disabled=false;
    $("scanStatus").textContent=successes===batch.length?tr("Added ", "已添加 ")+successes+tr(". Keep scanning or send the column.", " 条，继续扫码或整列发送"):
      tr("Read ", "识别 ")+successes+" / "+batch.length+tr(" photos. Crop the image or refocus and retry.", " 张。请裁掉多余背景并对焦重试。");
  };
}

$("dictate").onclick=()=>{$("transcript").focus();message(tr("Tap the microphone on your keyboard to dictate.", "请点手机键盘的麦克风，开始听写"));};
function voiceLock(busy){
  voiceBusy=busy;$("record").disabled=$("audioPick").disabled=busy;updateInput();
}
async function recognize(file){
  if(!file||voiceBusy||closed)return;
  if(!confirm(tr("Send this recording to your PC over unencrypted HTTP for offline transcription? Continue only on a trusted network with non-sensitive audio.", "把这段录音用局域网 HTTP 明文传到电脑离线转写？请确认网络可信，内容不敏感。")))return;
  const status=$("speechStatus");
  voiceLock(true);
  const ctl=new AbortController(),deadline=setTimeout(()=>ctl.abort(),35000);
  try{
    status.textContent=tr("Preparing audio…", "正在准备音频…");
    const audio=await pcm16(file);
    if(closed)return;
    status.textContent=tr("Transcribing on your PC…", "电脑正在离线转写…");
    const response=await fetch("/voice",{method:"POST",headers:{"Content-Type":"application/octet-stream",
      "X-Clip":token,"X-Language":$("language").value},signal:ctl.signal,body:audio,cache:"no-store"});
    if(response.status===403){end(tr("Session expired", "连接已失效"));return;}
    if(!response.ok)throw Error(tr("Check the Windows speech language pack or use keyboard dictation.", "电脑无法转写，请检查 Windows 语音识别语言包，或使用键盘听写"));
    const result=await response.json();
    if(closed)return;
    if(!result.text)throw Error(tr("No speech recognized. Move closer to the mic and try again.", "未听清，请靠近麦克风重试"));
    const input=$("transcript");
    input.value+=(input.value?"\n":"")+result.text;
    status.textContent=tr("Review the transcript above before sending.", "已转写，请在上方校对后发送");
  }catch(e){status.textContent=e.name==="AbortError"?tr("Timed out. Try again.", "等待超时，请重试"):e.message;}
  finally{clearTimeout(deadline);voiceLock(false);}
}
for(const id of ["voiceFile","audioFile"]){
  $(id).onchange=e=>{const f=e.target.files[0];e.target.value="";recognize(f);};
}
$("audioPick").onclick=()=>$("audioFile").click();
$("record").onclick=async()=>{
  if(recorder?.state==="recording"){recorder.stop();return;}
  if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder || !isSecureContext){
    $("voiceFile").click();return;
  }
  let stream;
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
    if(closed||document.hidden||$("voice-page").hidden){stream.getTracks().forEach(t=>t.stop());return;}
    recorder=new MediaRecorder(stream);
    const parts=[];
    recorder.ondataavailable=e=>parts.push(e.data);
    recorder.onstop=()=>{
      clearTimeout(recordingTimeout);stream.getTracks().forEach(t=>t.stop());
      $("record").textContent=tr("Record", "录音");$("audioPick").disabled=false;
      $("speechStatus").textContent=tr("Recording stopped", "录音已停止");
      if(!closed&&!document.hidden && !$("voice-page").hidden)recognize(new Blob(parts,{type:recorder.mimeType}));
    };
    recorder.start();$("record").textContent=tr("Stop", "停止录音");$("audioPick").disabled=true;
    $("speechStatus").textContent=tr("Recording for up to 19 seconds", "正在录音，最长 19 秒");
    recordingTimeout=setTimeout(()=>{if(recorder.state==="recording")recorder.stop();},19000);
  }catch{stream?.getTracks().forEach(t=>t.stop());message(tr("Recording unavailable. Pick audio or use keyboard dictation.", "录音不可用，请选择音频或使用输入法听写"));}
};
document.addEventListener("visibilitychange",()=>{
  if(document.hidden && recorder?.state==="recording")recorder.stop();
});
start();
