"""One-time conversion of the frozen MiniLM QA checkpoint, without retraining."""
import os,sys
os.environ.update(OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1')
from pathlib import Path
import torch
from transformers import BertForQuestionAnswering,BertConfig
from safetensors.torch import load_file
root=Path(sys.argv[1])
class Mini(torch.nn.Module):
    def __init__(self):
        super().__init__()
        cfg=BertConfig.from_json_file(str(root/'config.json'))
        cfg._attn_implementation='eager'
        self.reader=BertForQuestionAnswering(cfg)
        missing,_=self.reader.load_state_dict(load_file(root/'verified.safetensors'),strict=False)
        assert not missing
    def forward(self,ids,typ):
        o=self.reader(input_ids=ids,token_type_ids=typ,attention_mask=ids.ne(0).long(),output_hidden_states=True)
        return torch.stack([o.start_logits,o.end_logits],-1),o.hidden_states[-3]
torch.set_num_threads(1)
model=Mini().eval()
x=torch.ones(1,20,dtype=torch.long)
torch.onnx.export(model,(x,x*0),str(root/'mini_cpu.onnx'),opset_version=17,dynamo=False,input_names=['ids','typ'],
    output_names=['scores','hidden'],dynamic_axes={k:{0:'batch',1:'length'} for k in ('ids','typ','scores','hidden')})
print((root/'mini_cpu.onnx').stat().st_size)
