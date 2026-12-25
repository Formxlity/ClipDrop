"use strict";
const useChinese = typeof location !== "undefined" && location.hash.startsWith("#zh.");
function tr(english, simplified) { return useChinese ? simplified : english; }

// Only pixels are decoded. Nothing from the camera is sent to the host.
function decodePixels(z, grey, w, h) {
  const source = new z.RGBLuminanceSource(grey,w,h);
  const reader = new z.MultiFormatReader();
  const hints = new Map([[z.DecodeHintType.TRY_HARDER,true]]);
  for(const data of [source,source.invert()]){
    try {
      const bitmap = new z.BinaryBitmap(new z.HybridBinarizer(data));
      const result = reader.decode(bitmap,hints);
      if(result.getText().trim()) return result.getText();
    } catch {} finally { reader.reset(); }
  }
  throw Error("No barcode");
}

async function decodePhoto(file) {
  if(!file || file.size>24*1024*1024) throw Error("Image too large");
  const url=URL.createObjectURL(file);
  const img=new Image();
  try {
    await new Promise((resolve,reject)=>{img.onload=resolve;img.onerror=reject;img.src=url;});
    const canvas=document.createElement("canvas");
    const scale=Math.min(1,1800/Math.max(img.naturalWidth,img.naturalHeight));
    const w=Math.round(img.naturalWidth*scale), h=Math.round(img.naturalHeight*scale);
    for(const rotate of [false,true]) {
      canvas.width=rotate?h:w; canvas.height=rotate?w:h;
      const ctx=canvas.getContext("2d",{willReadFrequently:true});
      ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);
      if(rotate) {ctx.translate(h,0);ctx.rotate(Math.PI/2);}
      ctx.drawImage(img,0,0,w,h);
      const rgba=ctx.getImageData(0,0,canvas.width,canvas.height).data;
      const grey=new Uint8ClampedArray(w*h);
      for(let i=0;i<grey.length;i++) grey[i]=(rgba[4*i]+2*rgba[4*i+1]+rgba[4*i+2])>>2;
      try {return decodePixels(window.ZXing,grey,canvas.width,canvas.height);} catch{}
    }
    throw Error("No barcode");
  } finally { URL.revokeObjectURL(url); }
}

function scanColumn(text) {
  return text.split(/\r?\n/).map(x=>x.trim().replace(/[\t\x00-\x1f]/g," ")).filter(Boolean)
    .map(x=>/^[=+\-@＝＋－＠]/.test(x)?"'"+x:x).join("\n");
}

async function pcm16(file){
  if(!file || file.size>8*1024*1024) throw Error(tr("Choose an audio file up to 8 MB", "录音文件上限 8 MB"));
  const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext;
  if(!Offline) throw Error(tr("Audio decoding unavailable. Use keyboard dictation.", "当前浏览器不支持解码，请用输入法听写"));
  let buffer;
  try{
    buffer=await new Offline(1,1,16000).decodeAudioData(await file.arrayBuffer());
  }catch{throw Error(tr("Cannot decode audio. Choose WAV or use keyboard dictation.", "音频无法解码，请选择 WAV 文件或使用键盘听写"));}
  if(buffer.duration>20 || buffer.duration<0.1)throw Error(tr("Choose a recording between 0.1 and 20 seconds", "请选择 0.1 至 20 秒的录音"));
  const ctx=new Offline(1,Math.round(buffer.duration*16000),16000);
  const src=ctx.createBufferSource();src.buffer=buffer;src.connect(ctx.destination);src.start();
  const mono=(await ctx.startRendering()).getChannelData(0);
  const out=new DataView(new ArrayBuffer(mono.length*2));
  for(let i=0;i<mono.length;i++)out.setInt16(i*2,Math.round(Math.min(1,Math.max(-1,mono[i]))*32767),true);
  return out.buffer;
}
if(typeof module!=="undefined")module.exports={decodePixels,scanColumn};
