"""Offline knowledge distillation. Only SQuAD train articles used for gradients enter this pass."""
import os,sys,time,hashlib,json
os.environ.update(HF_HUB_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='2')
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuro_features import TOKEN
from tokenizers import BertWordPieceTokenizer
sq,d,c,out=map(Path,sys.argv[1:])
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
assert sha(sq)=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
assert sha(d/'verified.safetensors')=='240478c7251d5e55be35feb47177054b960259b9328af662ea3cee87ce9755a6'
index=np.load(c/'index.npy');tok=BertWordPieceTokenizer(str(d/'vocab.txt'),lowercase=True)
t=time.time()
def prepare():
    held={x['text'] for x in map(json.loads,open(d/'sq.jsonl'))}
    cache=[];idx=0
    for k,art in enumerate(json.loads(sq.read_bytes())['data']):
        for r in art['paragraphs']:
            text=r['context']
            if text in held:continue
            ms=list(TOKEN.finditer(text))
            if k%31:
                par=tok.encode(text,add_special_tokens=False)
                starts=np.array([m.start() for m in ms])
                ix=np.searchsorted(starts,np.asarray(par.offsets)[:,0],side='right')-1
                part=np.asarray(par.ids,dtype=np.int32)
            for question in r['qas']:
                ans=question['answers'][0]
                a=ans['answer_start'];b=a+len(ans['text'])
                hit=[j for j,m in enumerate(ms) if m.start()<b and m.end()>a]
                if not hit or len(hit)>36 or not TOKEN.search(question['question']):continue
                pi,n,qi,nq,u,v,dev=index[idx];left=max(0,min(hit[0]-140,len(ms)-320))
                assert u==hit[0]-left and v==hit[-1]-left and dev==(k%31==0)
                idx+=1
                if dev:continue
                q=tok.encode(question['question'],add_special_tokens=False).ids[:70]
                good=(ix>=left)&(ix<left+n)
                ids=[101]+q+[102]+part[good].tolist()+[102];p=len(q)+2
                if len(ids)>512:continue
                cache.append((len(ids),idx-1,p,np.array(ids,np.int32),ix[good]-left))
    assert idx==len(index)
    return cache
print('preparing',len(index),flush=True)
cache=prepare()
print('aligned',len(cache),round(time.time()-t,2),flush=True)
import torch
from transformers import BertForQuestionAnswering,BertConfig
from safetensors.torch import load_file
torch.set_num_threads(2)
cfg=BertConfig.from_json_file(str(d/'config.json'))
net=BertForQuestionAnswering(cfg)
missing,_=net.load_state_dict(load_file(d/'verified.safetensors'),strict=False);assert not missing
net.cuda().half().eval()
tokens=np.fromfile(c/'tokens.bin',np.int16).reshape(-1,10)
sums=torch.zeros((len(json.loads((c/'vocab.json').read_bytes()))+2,384),device='cuda')
cnt=torch.zeros((len(sums),1),device='cuda')
mentor=np.lib.format.open_memmap(out/'soft.npy',mode='w+',shape=(len(index),320,2),dtype='float16')
mentor[:]=-100
cache.sort(key=lambda z:z[0]);print('network ready',round(time.time()-t,1),flush=True)
with torch.inference_mode():
    for j in range(0,len(cache),64):
        batch=cache[j:j+64];width=batch[-1][0]
        ids=np.zeros((len(batch),width),np.int32)
        typ=np.zeros_like(ids);vocab=np.zeros_like(ids)
        for h,(n,i,p,ts,ix) in enumerate(batch):
            ids[h,:n]=ts;typ[h,p:n]=1
            vocab[h,p:n-1]=tokens[index[i,0]+ix,0]
        x=torch.as_tensor(ids,device='cuda')
        y=net(input_ids=x,token_type_ids=torch.as_tensor(typ,device='cuda'),attention_mask=x.ne(0),output_hidden_states=True)
        logits=torch.stack([y.start_logits,y.end_logits],-1).float().cpu().numpy()
        v=torch.as_tensor(vocab.ravel(),device='cuda').long()
        vec=y.hidden_states[5].reshape(-1,384).float()
        g=v>1
        sums.index_add_(0,v[g],vec[g]);cnt.index_add_(0,v[g],torch.ones_like(vec[g,:1]))
        for h,(n,i,p,ts,ix) in enumerate(batch):
            np.maximum.at(mentor[i],ix,logits[h,p:n-1])
        if j%6400==0:print('mentor',j,round(time.time()-t,1),flush=True)
    mean=sums/cnt.clamp_min(1)
    mean=mean-mean[2:].mean(0);mean[:2]=0
    torch.manual_seed(392)
    u,s,v=torch.pca_lowrank(mean,q=90,center=False)
    emb=u[:,:80]*s[:80].sqrt()
    np.save(out/'prior.npy',(emb/emb.std()).cpu().numpy())
    mentor.flush()
print('complete',len(cache),round(time.time()-t,2))
