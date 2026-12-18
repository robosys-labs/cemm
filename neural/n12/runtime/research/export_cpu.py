"""Export the trained span readers and verify input-length variation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch,numpy as np,onnxruntime as ort
from neuro_infer import model,ROOT
torch.manual_seed(44)
for name in ['grounder','second']:
    m,_=model(name)
    path=ROOT/(name+'.onnx')
    def inputs(n):return torch.randint(1,4,(1,n,10),dtype=torch.long)
    axes={'passage':{1:'passage_length'},'question':{1:'question_length'},'scores':{1:'passage_length'},'roles':{1:'passage_length'}}
    torch.onnx.export(m,(inputs(35),inputs(7)),str(path),input_names=['passage','question'],
          output_names=['scores','roles'],dynamic_axes=axes,opset_version=17,dynamo=False)
    s=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
    for l in [4,100,412]:
        x=inputs(l);y=inputs(11)
        ref=m(x,y)
        pred=s.run(None,{'passage':x.numpy(),'question':y.numpy()})
        errs=[abs(a.detach().numpy()-b).max() for a,b in zip(ref,pred)]
        print(name,l,errs,flush=True)
        assert max(errs)<.001
