import test from 'node:test'
import assert from 'node:assert/strict'
import {wav,commit} from '../app/panel/mobile.js'
test('WAV mono 16 kHz 25 s',()=>{
 const b=wav(new Float32Array(450000)),v=new DataView(b.buffer)
 assert.equal(b.length,800044)
 assert.equal(v.getUint16(22,true),1)
 assert.equal(v.getUint32(24,true),16000)
 assert.equal(v.getUint16(34,true),16)
})
const row={F:'Bomba',L:3},ops=[{columna_actualizar:'L',valor_actualizar:1}]
for(const mode of ['changed','denied','ok','unverified'])test(mode,async()=>{
 const calls=[]
 async function api(path,body){
  calls.push(path)
  if(!body)return mode==='changed'?{...row,L:4}:row
  if(path.endsWith('proposals'))return {...body,id:'p',status:'proposed'}
  if(path.endsWith('approve'))return {id:'p',status:mode==='denied'?'rejected':'approved'}
  return {status:'applied',verified_changes:[{verified:mode==='ok'}]}
 }
 const result=commit(api,10,row,ops)
 if(mode==='ok')await result
 else await assert.rejects(result)
 const base='/review/proposals'
 assert.deepEqual(calls,['/panel/row/10',base,base+'/p/approve',base+'/p/apply'].slice(0,mode==='changed'?1:mode==='denied'?3:4))
})
