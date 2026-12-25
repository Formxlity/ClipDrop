const assert = require('node:assert/strict');
const z=require('../web/zxing.js');
const {decodePixels,scanColumn}=require('../web/input.js');
const qr = new z.QRCodeWriter().encode('ClipDrop-2026',z.BarcodeFormat.QR_CODE,256,256,new Map());
const qpixels = new Uint8ClampedArray(256*256);
for(let y=0;y<256;y++)for(let x=0;x<256;x++)qpixels[256*y+x]=qr.get(x,y)?0:255;
assert.equal(decodePixels(z,qpixels,256,256),'ClipDrop-2026');
console.log('PASS QR');
const digits = ['0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011'];
const invert=s=>s.replace(/[01]/g,x=>x==='0'?'1':'0');
const left='006381'.split('').map((n,i)=>'LGLLGG'[i]==='L'?digits[n]:invert([...digits[n]].reverse().join(''))).join('');
const right='333931'.split('').map(n=>invert(digits[n])).join('');
const bits='0'.repeat(13)+'101'+left+'01010'+right+'101'+'0'.repeat(13);
const w=bits.length*4,h=180,bpixels=new Uint8ClampedArray(w*h);
for(let y=0;y<h;y++)for(let x=0;x<w;x++)bpixels[y*w+x]=(y>10&&y<170&&bits[x>>2]==='1')?0:255;
assert.equal(decodePixels(z,bpixels,w,h),'4006381333931');
console.log('PASS EAN-13');
assert.equal(scanColumn("00123\r\n=1+2\n\nA\tB"),"00123\n'=1+2\nA B");
console.log('PASS spreadsheet column');
if(process.argv[2]){
  const fs=require('node:fs');
  fs.writeFileSync(process.argv[2]+'/qr.pgm',Buffer.concat([Buffer.from('P5\n256 256\n255\n'),Buffer.from(qpixels)]));
  fs.writeFileSync(process.argv[2]+'/ean.pgm',Buffer.concat([Buffer.from('P5\n'+w+' '+h+'\n255\n'),Buffer.from(bpixels)]));
}
