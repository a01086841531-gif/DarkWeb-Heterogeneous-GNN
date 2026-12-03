from experiment_common import *
import torch.nn.functional as F
from torch_geometric.nn import GATv2Conv, GCNConv, SAGEConv

class HomoPredictor(torch.nn.Module):
    def __init__(self,kind):
        super().__init__(); self.kind=kind
        if kind=='HomoGAT': self.conv=GATv2Conv(1,HIDDEN_DIM,heads=1,add_self_loops=False)
        elif kind=='HomoGCN': self.conv=GCNConv(1,HIDDEN_DIM,add_self_loops=False,normalize=False)
        elif kind=='HomoSAGE': self.conv=SAGEConv(1,HIDDEN_DIM,aggr='mean',root_weight=False,normalize=False)
        else: raise ValueError(kind)
        self.lin=torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)
    def forward(self,x,edges):
        if self.kind=='HomoGCN':
            src,dst=edges; n=x.size(0)
            out=torch.bincount(src,minlength=n).float().clamp(min=1).pow(-.5)
            inc=torch.bincount(dst,minlength=n).float().clamp(min=1).pow(-.5)
            z=self.conv(x,edges,out[src]*inc[dst])
        else: z=self.conv(x,edges)
        return self.lin(z)

def logits(z,pairs,ng):
    g,c=pairs; return (z[g]*z[ng+c]).sum(dim=1)

def main():
    ng,nc,f,t,graph=prepare()
    for kind in ('HomoGAT','HomoGCN','HomoSAGE'):
        results=[]
        for seed in SEEDS:
            seed_all(seed)
            x,edges,s,counts=split_graph(ng,nc,f,t,seed)
            model=HomoPredictor(kind)
            opt=torch.optim.Adam(model.parameters(),lr=LR,weight_decay=WEIGHT_DECAY)
            for epoch in range(1,EPOCHS+1):
                model.train(); opt.zero_grad(); z=model(x,edges)
                loss=-F.logsigmoid(logits(z,s['train_pos'],ng)).mean()-F.logsigmoid(-logits(z,s['train_neg'],ng)).mean()
                loss.backward(); opt.step()
                if epoch%20==0: print(f'{kind} | Seed {seed} | Epoch {epoch} | Loss {loss.item():.4f}')
            model.eval()
            with torch.no_grad():
                z=model(x,edges); scores=torch.cat([logits(z,s[k],ng) for k in ('test_pos','test_neg')]).sigmoid().numpy()
            r=evaluate(scores,s,counts,seed); results.append(r); print(r['metrics'])
        extra=dict(gnn_layers=1,epochs=EPOCHS,lr=LR,weight_decay=WEIGHT_DECAY,relation_types='merged directed',projection='shared',operator={'HomoGAT':'GATv2Conv','HomoGCN':'GCNConv','HomoSAGE':'SAGEConv'}[kind])
        if kind=='HomoGCN': extra['normalization']='merged directed out/in degree'
        if kind=='HomoSAGE': extra.update(root_weight=False,aggregation='mean')
        if kind=='HomoGAT': extra['heads']=1
        save(kind,graph,results,extra)
if __name__=='__main__': main()
