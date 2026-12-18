"""CPU replica of the prior MiniLM reader, seed 17 dense task heads."""
def build(base,gpu=False):
    import torch
    from transformers import BertTokenizerFast,BertConfig,BertForQuestionAnswering
    from safetensors.torch import load_file
    from torch.nn import functional as F
    torch.set_num_threads(1)
    tok=BertTokenizerFast(vocab_file=str(base/'vocab.txt'),do_lower_case=True)
    net=BertForQuestionAnswering(BertConfig.from_json_file(str(base/'config.json')))
    absent,_=net.load_state_dict(load_file(base/'verified.safetensors'),strict=False)
    assert not absent
    net.eval()
    sq=load_file(base/'sq_dense17.safetensors')
    mc=load_file(base/'mc_dense17.safetensors')
    scale=load_file(base/'mc_scale.safetensors')['scale']
    if gpu and torch.cuda.is_available():
        net.cuda()
        torch.set_default_device('cuda')
        sq={k:v.cuda() for k,v in sq.items()}
        mc={k:v.cuda() for k,v in mc.items()}
        scale=scale.cuda()
    def head(x,h):
        def layer(z,k):return F.linear(z,h['heads.0.'+k+'.weight'],h['heads.0.'+k+'.bias'])
        return layer(F.gelu(layer(x,'0')),'2')
    @torch.inference_mode()
    def predict(t,q,o):
        if not o:
            e=tok(q,t,return_offsets_mapping=True,truncation='only_second',max_length=512,stride=128,return_overflowing_tokens=True)
            best=-1e9;answer=''
            for z in e.encodings:
                ix=[a for a,b in enumerate(z.sequence_ids) if b==1]
                ref=net(input_ids=torch.tensor([z.ids]),token_type_ids=torch.tensor([z.type_ids]),
                        attention_mask=torch.ones(1,len(z.ids),dtype=torch.long),output_hidden_states=True)
                x=F.layer_norm(ref.hidden_states[-3][0,ix],(384,))
                s=torch.stack([ref.start_logits,ref.end_logits],-1)[0,ix]+head(x,sq)
                n=len(ix)
                j=torch.arange(n)[:,None]+torch.arange(30)
                scores=s[:,0,None]+s[j.clamp_max(n-1),1]
                scores[j>=n]=-1e8
                a,k=divmod(int(scores.argmax()),30)
                if float(scores[a,k])>best:
                    best=float(scores[a,k])
                    answer=t[z.offsets[ix[a]][0]:z.offsets[ix[a+k]][1]]
            return answer,-1
        def enc(t):return tok.encode(t,add_special_tokens=False,verbose=False)
        q=enc(q);opts=[enc(a) for a in o];text=enc(t)
        width=508-len(q)-max(map(len,opts))
        assert width>96
        rows=[];start=0
        while True:
            story=text[start:start+width]
            for a in opts:
                pre=[101]+q+[102]+a+[102]
                rows.append((pre+story+[102],len(q)+2,len(pre)-1,len(pre)))
            if start+width>=len(text):break
            start+=width-96
        n=max(len(x[0]) for x in rows)
        ids=torch.tensor([a+[0]*(n-len(a)) for a,*_ in rows])
        l,h,s=(torch.tensor([r[i] for r in rows])[:,None] for i in (1,2,3))
        pos=torch.arange(n)[None,:]
        out=net(input_ids=ids,attention_mask=ids.ne(0).long(),token_type_ids=(pos>=s).long(),output_hidden_states=True)
        v=out.hidden_states[-3]
        mask=((pos>=l)&(pos<h)).float()
        ctx=(pos>=s)&ids.ne(0)&ids.ne(102)
        ov=(mask.unsqueeze(-1)*v).sum(1)/mask.sum(1,keepdim=True)
        scores=torch.stack([out.start_logits,out.end_logits],-1)
        active=scores.masked_fill(~ctx[...,None],-1e4)
        ev=(active.softmax(1).mean(-1).unsqueeze(-1)*v).sum(1)
        feat=torch.cat((v[:,0],ov,ov*ev,active.max(1).values,scores[:,0]),1).reshape(-1,len(o),1156).mean(0)
        logits=head(((feat-feat.mean(0))/scale).clamp(-6,6),mc)
        return '',int(logits.argmax())
    return predict
