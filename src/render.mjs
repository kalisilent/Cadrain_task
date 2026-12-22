// One local, offline Chromium instance per worker. Commands travel over inherited pipes.
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
const profile=resolve('tmp','render-'+process.argv[2]);
const chrome=process.env.CHROME || (process.platform==='win32' ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe' : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');
const browser=spawn(chrome,['--headless','--remote-debugging-pipe','--user-data-dir='+profile,'--no-first-run','--disable-background-networking','--disable-sync','--disable-extensions','--disable-component-update','--disable-gpu','--hide-scrollbars','--disable-default-apps','--disable-background-timer-throttling','--no-default-browser-check'],{stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});
const pending=new Map();
let next=0,buffer='';
browser.stdio[4].setEncoding('utf8');
browser.stdio[4].on('data',s=>{
 const pieces=(buffer+s).split('\0');
 buffer=pieces.pop();
 for(const part of pieces){
  const msg=JSON.parse(part);
  if(pending.has(msg.id)){pending.get(msg.id)(msg);pending.delete(msg.id)}
 }
});
function call(method,params={},sessionId){
 return new Promise((ok,fail)=>{
  const id=++next;
  const timeout=setTimeout(()=>fail(Error('Timeout: '+method)),45000);
  pending.set(id,r=>{clearTimeout(timeout);if(r.error)fail(Error(r.error.message));else ok(r.result)});
  browser.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0');
 });
}
try {
 const {targetId}=await call('Target.createTarget',{url:'about:blank'});
 const {sessionId}=await call('Target.attachToTarget',{targetId,flatten:true});
 const send=(method,params)=>call(method,params,sessionId);
 const {frameTree}=await send('Page.getFrameTree');
 await send('Network.enable');
 await send('Network.setBlockedURLs',{urls:['http://*','https://*']});
 async function snap(path){
  const {data}=await send('Page.captureScreenshot',{format:'png',optimizeForSpeed:true});
  writeFileSync(path,Buffer.from(data,'base64'));
 }
 for await(const line of createInterface({input:process.stdin})){
  const {html,width,height,path,reference}=JSON.parse(line);
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
  await send('Page.setDocumentContent',{frameId:frameTree.frame.id,html});
  const result=await send('Runtime.evaluate',{expression:'document.fonts.ready.then(()=>document.title)',awaitPromise:true,returnByValue:true});
  const info=JSON.parse(result.result.value);
  await snap(path);
  if(reference){
   await send('Runtime.evaluate',{expression:"document.querySelectorAll('[data-p]').forEach(e=>e.style.visibility='hidden');document.querySelectorAll('canvas').forEach(c=>{const ctx=c.getContext('2d');ctx.fillStyle='#e5edf9';ctx.fillRect(0,36,c.width,42)})"});
   await snap(reference);
  }
  console.log(JSON.stringify(info));
 }
} finally {browser.kill()}
