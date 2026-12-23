import {readFileSync, lstatSync, writeFileSync, mkdirSync, existsSync} from 'node:fs';
import {homedir} from 'node:os';
import {join, resolve, extname,dirname} from 'node:path';
import {randomUUID, createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';

const [cmd,arg,id] = process.argv.slice(2);
const root = join(homedir(),'.config','fal');
const dir = join(root,'jobs');
const api = 'https://api.fal.ai/v1/';
const stop = msg => {throw new Error(msg)};
const print = value => console.log(JSON.stringify(value,null,2));
const hex = obj => createHash('sha256').update(JSON.stringify(obj)).digest('hex');
const falFile = u => {try{const x=new URL(u);return x.protocol==='https:'&&/(^|\.)fal\.(media|ai|run)$/.test(x.hostname)}catch{return false}};
const safeId = s => /^[a-z0-9_-]{1,128}$/i.test(s||'') && !!s;
let key;
async function call(url,body,extra={}) {
  const res=await fetch(url,{
    method:body?'POST':'GET',redirect:'error',signal:AbortSignal.timeout(30000),
    headers:{Authorization:'Key '+key,'Content-Type':'application/json',...extra},
    body:body?JSON.stringify(body):undefined
  });
  if(!res.ok) {
    const data=await res.json().catch(()=>({}));
    stop('fal HTTP '+res.status+' '+(data.error?.type||data.error?.message||'Request failed'));
  }
  return res.json();
}
async function price(job) {
  const {model,input,seconds,quality}=job;
  if(!/^(alibaba\/happy-wan\/|bytedance\/seedance-2\.5\/|fal-ai\/kling-video\/)[a-z0-9._/-]+$/i.test(model)
      || model.includes('..') || !input || Array.isArray(input) || typeof input!=='object'
      || !(Number.isFinite(seconds)&&seconds>0) || !quality?.trim()
      || input.duration!=null && Number(input.duration)!==seconds
      || [input.n,input.count,input.num_outputs,input.num_videos].some(x=>x!=null&&Number(x)!==1))
    stop('Expected one video with an exact fal endpoint, input, seconds and quality.');
  const quote=await call(api+'models/pricing/estimate?expand=account_pricing',{items:[{endpoint_id:model,input}]});
  const usd=quote.cost_total;
  if(quote.status!=='complete'||quote.confidence!=='exact'||quote.currency!=='USD'
     ||quote.items?.length!==1||quote.items[0].endpoint_id!==model||quote.items[0].warnings?.length
     ||usd==null||usd===''||!Number.isFinite(+usd)||+usd<0)
    stop('Exact total unavailable. No generation submitted.');
  return {model,seconds,quality,usd};
}
async function main(){
  const path=join(root,'api-key');
  if(!existsSync(path))stop('No fal key yet. See Generating video in README.md.');
  const st=lstatSync(path);
  if(!st.isFile()||st.mode&0o077||st.uid!==process.getuid())stop('Expected a private, owner-only key file.');
  key=readFileSync(path,'utf8').trim();
  if(!/^[^:\s]+:[^:\s]+$/.test(key))stop('Save the raw fal key alone in ~/.config/fal/api-key');
  if(cmd==='check'){
    const data=await call(api+'models?limit=1');
    if(!data.models?.length)stop('No model returned.');
    return console.log('fal authentication verified via read-only model discovery.');
  }
  if(['models','schema','pricing'].includes(cmd)){
    const out=execFileSync(join(homedir(),'.genmedia/bin/genmedia'),[cmd,arg,'--json'],{
      env:{HOME:homedir(),PATH:process.env.PATH,FAL_KEY:key},stdio:['ignore','pipe','pipe'],maxBuffer:8000000});
    return print(JSON.parse(out));
  }
  if(cmd==='upload'){
    // References only. Requires the filmmaker's permission first, see AGENTS.md.
    const file=resolve(arg||'');
    if(!['.jpg','.jpeg','.png','.webp','.mp4','.mov','.webm'].includes(extname(file).toLowerCase())
       ||!existsSync(file)||!lstatSync(file).isFile())stop('Expected one local image or video file.');
    const out=execFileSync(join(homedir(),'.genmedia/bin/genmedia'),['upload',file,'--json'],{
      env:{HOME:homedir(),PATH:process.env.PATH,FAL_KEY:key},stdio:['ignore','pipe','pipe'],maxBuffer:8000000});
    const url=JSON.parse(out).cdn_url;
    if(!falFile(url))stop('Upload outcome unknown. The file may have been sent. Do not upload it again.');
    return print({file,url});
  }
  if(['status','result','download'].includes(cmd)){
    if(!safeId(arg))stop('Invalid request ID');
    if(cmd==='download'&&(!id||extname(id).toLowerCase()!=='.mp4'||existsSync(id)))stop('Choose a new .mp4 path.');
    const record=JSON.parse(readFileSync(join(dir,arg+'.job'),'utf8'));
    const url=new URL(cmd==='status'?record.status_url:record.response_url);
    if(url.origin!=='https://queue.fal.run'||!url.pathname.includes('/requests/'+arg))stop('Unrecognized job URL');
    const data=await call(url);
    if(cmd!=='download')return print(data);
    const video=data.video?.url;
    if(!falFile(video))stop('No fal video in this result.');
    mkdirSync(dirname(resolve(id)),{recursive:true});
    // The key never leaves fal's API, so this request carries none.
    const res=await fetch(video,{redirect:'error',signal:AbortSignal.timeout(300000)});
    if(!res.ok)stop('Download failed: HTTP '+res.status);
    writeFileSync(id,Buffer.from(await res.arrayBuffer()),{flag:'wx'});
    return print({requestId:arg,file:resolve(id)});
  }
  if(!['quote','submit'].includes(cmd))stop('Use check, models, pricing, schema, quote, submit, upload, status, result or download.');
  const job=JSON.parse(readFileSync(arg,'utf8'));
  if(cmd==='quote'){
    const details=await price(job);
    const approvalId=randomUUID();
    mkdirSync(dir,{recursive:true,mode:0o700});
    writeFileSync(join(dir,approvalId),hex({job,details}),{mode:0o600,flag:'wx'});
    return print({...details,approvalId});
  }
  if(!safeId(id))stop('Approval required.');
  const ticket=join(dir,id);
  const approved=readFileSync(ticket,'utf8');
  writeFileSync(ticket+'.used',new Date().toISOString(),{flag:'wx',mode:0o600});
  const details=await price(job);
  if(hex({job,details})!==approved)stop('Request or price changed. New approval required.');
  const result=await call('https://queue.fal.run/'+job.model,job.input,{'X-Fal-No-Retry':'1'});
  if(!safeId(result.request_id))stop('Submission outcome unknown. Do not resubmit.');
  print({requestId:result.request_id});
  writeFileSync(join(dir,result.request_id+'.job'),JSON.stringify(result),{mode:0o600,flag:'wx'});
}
main().catch(e=>{
  const msg=e.code==='EEXIST'?'Already used. No resubmission.':String(e.message);
  console.error(key?msg.replaceAll(key,'[hidden]'):msg);
  process.exitCode=1;
});
