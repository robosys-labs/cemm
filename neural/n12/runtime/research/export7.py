from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch,numpy as np,onnxruntime as ort
from student7 import Interpreter
class Grounder(Interpreter):
    def forward(self,p,q):return super().forward(p,q)[:2]
from safetensors.torch import load_file
cache,dst=map(Path,sys.argv[1:])
torch.set_num_threads(2)
state=load_file(cache/'student7.safetensors')
m=Grounder(len(state['emb.0.weight']))
m.load_state_dict(state);m.eval()
path=dst/'student7.onnx'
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
    print(l,errs,flush=True)
    assert max(errs)<.001
