"""The same MiniLM and dense seed-17 heads using ONNX Runtime and NumPy only."""
def build(base):
    import numpy as np,onnxruntime as ort
    from safetensors.numpy import load_file
    from tokenizers import BertWordPieceTokenizer
    from math import erf
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=1
    opt.inter_op_num_threads=1
    opt.add_session_config_entry('session.intra_op.allow_spinning','0')
    session=ort.InferenceSession(str(base/'mini_cpu.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
    tok=BertWordPieceTokenizer(str(base/'vocab.txt'),lowercase=True)
    sq=load_file(base/'sq_dense17.safetensors')
    mc=load_file(base/'mc_dense17.safetensors')
    scale=load_file(base/'mc_scale.safetensors')['scale']
    def head(x,h):
        def layer(z,i):return z@h['heads.0.'+i+'.weight'].T+h['heads.0.'+i+'.bias']
        v=layer(x,'0')
        return layer(v*.5*(1+np.vectorize(erf,otypes=['f'])(v/np.sqrt(2.0))),'2')
    def enc(t):return tok.encode(t,add_special_tokens=False)
    def predict(t,q,opts):
        qe=enc(q);te=enc(t)
        qt=qe.ids;ids=te.ids
        if not opts:
            pre=[101]+qt+[102]
            cap=511-len(pre);a=0;answer='';best=-1e10
            while True:
                body=ids[a:a+cap]
                z=np.array([pre+body+[102]],np.int64)
                s,v=session.run(None,{'ids':z,'typ':(np.arange(z.shape[1])[None]>=len(pre)).astype(np.int64)})
                u=v[0,len(pre):-1];x=(u-u.mean(-1,keepdims=True))/np.sqrt(u.var(-1,keepdims=True)+1e-5)
                scores=s[0,len(pre):-1]+head(x,sq)
                j=np.arange(len(body))[:,None]+np.arange(30)
                joint=scores[:,0,None]+scores[j.clip(max=len(body)-1),1]
                joint[j>=len(body)]=-1e8
                i,r=divmod(int(joint.argmax()),30)
                if joint[i,r]>best:
                    best=joint[i,r];off=te.offsets
                    answer=t[off[a+i][0]:off[a+i+r][1]]
                if a+cap>=len(ids):break
                a+=cap-128
            return answer,-1
        o=[enc(x).ids for x in opts]
        n=508-len(qt)-max(map(len,o))
        start=0;rows=[]
        while True:
            story=ids[start:start+n]
            for ans in o:
                pre=[101]+qt+[102]+ans+[102]
                rows.append((pre+story+[102],len(qt)+2,len(pre)-1,len(pre)))
            if start+n>=len(ids):break
            start+=n-96
        width=max(len(x[0]) for x in rows)
        ids=np.array([a+[0]*(width-len(a)) for a,*_ in rows],np.int64)
        l,h,s=(np.array([r[i] for r in rows])[:,None] for i in (1,2,3))
        pos=np.arange(width)[None]
        scores,v=session.run(None,{'ids':ids,'typ':(pos>=s).astype(np.int64)})
        mask=((pos>=l)&(pos<h)).astype('f')
        ctx=(pos>=s)&(ids!=0)&(ids!=102)
        ov=(mask[...,None]*v).sum(1)/mask.sum(1,keepdims=True)
        active=np.where(ctx[...,None],scores,-1e4)
        weights=np.exp(active-active.max(1,keepdims=True))
        ev=((weights/weights.sum(1,keepdims=True)).mean(-1)[...,None]*v).sum(1)
        feat=np.concatenate((v[:,0],ov,ov*ev,active.max(1),scores[:,0]),1).reshape(-1,len(o),1156).mean(0)
        logits=head(((feat-feat.mean(0))/scale).clip(-6,6),mc)
        return '',int(logits.argmax())
    return predict
