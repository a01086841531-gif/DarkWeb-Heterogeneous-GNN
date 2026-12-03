import os
import json
import random
from getpass import getpass
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from neo4j import GraphDatabase
from torch_geometric.data import HeteroData
from torch_geometric.nn import GATv2Conv, GCNConv, SAGEConv, HeteroConv
from sklearn.metrics import (roc_auc_score, accuracy_score, precision_score,
                             recall_score, f1_score, confusion_matrix)

TRAIN_RATIOS = [0.7, 0.8, 0.9]
SEEDS = [42, 43, 44, 45, 46]
HIDDEN_DIM = 32
EPOCHS = 100
LR = 0.005
WEIGHT_DECAY = 5e-4
THRESHOLD = 0.6
TARGET = 'association'
DEVICE = torch.device('cpu')
OUT_DIR = Path(__file__).resolve().parent / 'training_ratio_results'
FROM = ('Group', 'from', 'Country')
TO = ('Country', 'to', 'Group')


def load_graph():
    password = os.getenv('NEO4J_PASSWORD') or getpass('Neo4j password: ')
    with GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', password)) as driver:
        with driver.session() as session:
            rows = list(session.run('''
                MATCH (g:Group)-[:from]->(c:Country)
                RETURN elementId(g) AS gid, elementId(c) AS cid, 'from' AS rel
                UNION
                MATCH (c:Country)-[:to]->(g:Group)
                RETURN elementId(g) AS gid, elementId(c) AS cid, 'to' AS rel
            '''))
    if not rows:
        raise ValueError('No Group–Country relationships found.')
    groups = sorted({r['gid'] for r in rows})
    countries = sorted({r['cid'] for r in rows})
    gi = {n:i for i,n in enumerate(groups)}
    ci = {n:i for i,n in enumerate(countries)}
    f = {(gi[r['gid']], ci[r['cid']]) for r in rows if r['rel']=='from'}
    t = {(gi[r['gid']], ci[r['cid']]) for r in rows if r['rel']=='to'}
    return len(groups), len(countries), f, t


def edge_tensor(pairs):
    return torch.tensor(sorted(pairs), dtype=torch.long).reshape(-1,2).T.contiguous()


def split_graph(ng, nc, f, t, seed, ratio):
    rng = random.Random(seed)
    observed = f | t
    targets = sorted(observed if TARGET == 'association' else f)
    if len(targets) < 2 or not 0 < ratio < 1:
        raise ValueError('Insufficient targets or invalid train ratio.')
    rng.shuffle(targets)
    cut = int(len(targets)*ratio)
    if not 0 < cut < len(targets):
        raise ValueError('Empty train or test split.')
    train, test = set(targets[:cut]), set(targets[cut:])
    train_f, train_t = f-test, t-test
    pool = [(g,c) for g in range(ng) for c in range(nc) if (g,c) not in observed]
    if len(pool) < len(train)+len(test):
        raise ValueError('Not enough unobserved pairs for disjoint 1:1 negatives.')
    negatives = rng.sample(pool, len(train)+len(test))
    train_neg, test_neg = set(negatives[:len(train)]), set(negatives[len(train):])
    assert not train & test
    assert not (train_f | train_t) & test
    assert not train_neg & test_neg
    assert not (train_neg | test_neg) & observed
    data = HeteroData()
    gd, cd = torch.zeros(ng,1), torch.zeros(nc,1)
    for relation in (train_f, train_t):
        for g,c in relation:
            gd[g,0] += 1
            cd[c,0] += 1
    data['Group'].x, data['Country'].x = gd, cd
    data[FROM].edge_index = edge_tensor(train_f)
    data[TO].edge_index = edge_tensor(train_t).flip(0)
    counts = dict(train_positive=len(train), test_positive=len(test),
                  train_negative=len(train_neg), test_negative=len(test_neg),
                  message_from=len(train_f), message_to=len(train_t),
                  isolated_groups=int((gd==0).sum()), isolated_countries=int((cd==0).sum()))
    return data.to(DEVICE), [edge_tensor(p).to(DEVICE) for p in (train,train_neg,test,test_neg)], counts


class GATLinkPredictor(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = HeteroConv({
            FROM: GATv2Conv((1,1), HIDDEN_DIM, heads=1, add_self_loops=False),
            TO: GATv2Conv((1,1), HIDDEN_DIM, heads=1, add_self_loops=False)
        }, aggr='sum')
        self.group_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)
        self.country_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)

    def forward(self,data):
        z = self.conv(data.x_dict,data.edge_index_dict)
        return {'Group':self.group_lin(z['Group']), 'Country':self.country_lin(z['Country'])}


class GCNLinkPredictor(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.from_conv = GCNConv(1,HIDDEN_DIM,add_self_loops=False,normalize=False)
        self.to_conv = GCNConv(1,HIDDEN_DIM,add_self_loops=False,normalize=False)
        self.group_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)
        self.country_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)

    def normalize_edges(self,edge_index,num_nodes):
        src,dst = edge_index
        out_degree = torch.bincount(src,minlength=num_nodes).float()
        in_degree = torch.bincount(dst,minlength=num_nodes).float()
        return out_degree.clamp(min=1).pow(-0.5)[src] * in_degree.clamp(min=1).pow(-0.5)[dst]

    def forward(self,data):
        group_x,country_x = data['Group'].x,data['Country'].x
        ng,nc = group_x.size(0),country_x.size(0)
        x = torch.cat([group_x,country_x],dim=0)
        from_edge = data[FROM].edge_index.clone()
        from_edge[1] += ng
        to_edge = data[TO].edge_index.clone()
        to_edge[0] += ng
        from_z = self.from_conv(x,from_edge,self.normalize_edges(from_edge,ng+nc))
        to_z = self.to_conv(x,to_edge,self.normalize_edges(to_edge,ng+nc))
        return {'Group':self.group_lin(to_z[:ng]), 'Country':self.country_lin(from_z[ng:])}


class SAGELinkPredictor(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = HeteroConv({
            FROM:SAGEConv((1,1),HIDDEN_DIM,aggr='mean',normalize=False,root_weight=False),
            TO:SAGEConv((1,1),HIDDEN_DIM,aggr='mean',normalize=False,root_weight=False)
        },aggr='sum')
        self.group_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)
        self.country_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)

    def forward(self,data):
        z = self.conv(data.x_dict,data.edge_index_dict)
        return {'Group':self.group_lin(z['Group']), 'Country':self.country_lin(z['Country'])}


MODELS = {'HeteroGAT':GATLinkPredictor,'HeteroGCN':GCNLinkPredictor,'HeteroSAGE':SAGELinkPredictor}
MODEL_CONFIG = {
    'HeteroGAT':dict(operator='GATv2Conv',heads=1,add_self_loops=False),
    'HeteroGCN':dict(operator='GCNConv',normalization='relation-wise bipartite degree',add_self_loops=False),
    'HeteroSAGE':dict(operator='SAGEConv',aggregation='mean',root_weight=False,normalize=False)
}


def logits(z,edges):
    g,c = edges
    return (z['Group'][g]*z['Country'][c]).sum(dim=1)


def run(ng,nc,f,t,seed,ratio,model_name):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    data,(trp,trn,tep,ten),counts = split_graph(ng,nc,f,t,seed,ratio)
    model = MODELS[model_name]().to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(),lr=LR,weight_decay=WEIGHT_DECAY)
    for epoch in range(1,EPOCHS+1):
        model.train()
        optimizer.zero_grad()
        z = model(data)
        loss = -F.logsigmoid(logits(z,trp)).mean() - F.logsigmoid(-logits(z,trn)).mean()
        loss.backward()
        optimizer.step()
        if epoch % 20 == 0:
            print(f'{model_name} | Ratio {ratio} | Seed {seed} | Epoch {epoch:3d} | Loss {loss.item():.4f}')
    model.eval()
    with torch.no_grad():
        z = model(data)
        scores = torch.cat([logits(z,tep),logits(z,ten)]).sigmoid().cpu().numpy()
    y = np.r_[np.ones(tep.shape[1]),np.zeros(ten.shape[1])]
    pred = (scores >= THRESHOLD).astype(int)
    metrics = dict(AUC=roc_auc_score(y,scores),Accuracy=accuracy_score(y,pred),
                   Precision=precision_score(y,pred,zero_division=0),
                   Recall=recall_score(y,pred,zero_division=0),F1=f1_score(y,pred,zero_division=0))
    tn,fp,fn,tp = confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(seed=seed,counts=counts,metrics=metrics,
                confusion=dict(TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp)),
                split={k:v.T.cpu().tolist() for k,v in zip(('train_pos','train_neg','test_pos','test_neg'),(trp,trn,tep,ten))})


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    OUT_DIR.mkdir(parents=True,exist_ok=True)
    ng,nc,f,t = load_graph()
    graph = dict(groups=ng,countries=nc,from_edges=len(f),to_edges=len(t),unique_pairs=len(f|t),overlapping_pairs=len(f&t))
    print('Graph:',graph)
    if (ng,nc,len(f),len(t),len(f|t)) != (104,246,132,1520,1632):
        print('WARNING: Graph counts differ from previous experiments.')
    table = {}
    for ratio in TRAIN_RATIOS:
        table[str(ratio)] = {}
        reference_splits = None
        for model_name in MODELS:
            print('\n', '='*60, '\n', model_name, 'Training ratio:',ratio)
            results = [run(ng,nc,f,t,seed,ratio,model_name) for seed in SEEDS]
            splits = [r['split'] for r in results]
            if reference_splits is None:
                reference_splits = splits
            else:
                assert splits == reference_splits, 'Model splits differ!'
            summary = {k:dict(mean=float(np.mean([r['metrics'][k] for r in results])),
                              std=float(np.std([r['metrics'][k] for r in results],ddof=0)))
                       for k in results[0]['metrics']}
            auc_values = [r['metrics']['AUC'] for r in results]
            config = dict(model=model_name,target=TARGET,train_ratio=ratio,seeds=SEEDS,
                          hidden_dim=HIDDEN_DIM,gnn_layers=1,epochs=EPOCHS,lr=LR,
                          weight_decay=WEIGHT_DECAY,threshold=THRESHOLD,negative_ratio=1.0,
                          device=str(DEVICE),torch_version=str(torch.__version__),**MODEL_CONFIG[model_name])
            payload = dict(graph=graph,config=config,runs=results,summary=summary,best_auc=max(auc_values))
            out = OUT_DIR / f'{model_name}_clean_{TARGET}_{ratio}.json'
            out.write_text(json.dumps(payload,indent=2),encoding='utf-8')
            table[str(ratio)][model_name] = dict(mean_auc=summary['AUC']['mean'],std_auc=summary['AUC']['std'],best_auc=max(auc_values),auc_values=auc_values)
            for k,v in summary.items():
                print(f"{k}: {v['mean']:.4f} ± {v['std']:.4f}")
            print('Saved:',out)
    for best in (False,True):
        print('\nTABLE 7:', 'Best AUC' if best else 'Mean AUC ± Std')
        print(f"{'Ratio':<10}"+''.join(f'{m:<24}' for m in MODELS))
        for ratio in TRAIN_RATIOS:
            row = f'{ratio:<10}'
            for m in MODELS:
                r = table[str(ratio)][m]
                value = f"{r['best_auc']:.4f}" if best else f"{r['mean_auc']:.4f} ± {r['std_auc']:.4f}"
                row += f'{value:<24}'
            print(row)
    out = OUT_DIR / 'TrainingRatio_summary.json'
    out.write_text(json.dumps(dict(graph=graph,results=table),indent=2),encoding='utf-8')
    print('Saved:',out)


if __name__ == '__main__':
    main()
