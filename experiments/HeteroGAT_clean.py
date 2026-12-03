import os
import json
import random
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from neo4j import GraphDatabase
from torch_geometric.data import HeteroData
from torch_geometric.nn import GATv2Conv, HeteroConv
from sklearn.metrics import (roc_auc_score, accuracy_score, precision_score,
                             recall_score, f1_score, confusion_matrix)

TRAIN_RATIO = 0.9
SEEDS = [42, 43, 44, 45, 46]
HIDDEN_DIM = 32
EPOCHS = 100
LR = 0.005
WEIGHT_DECAY = 5e-4
THRESHOLD = 0.5
# association: union of from/to; from: legacy target, still removes held-out pairs from both relations
TARGET = 'association'
DEVICE = torch.device('cpu')  # reproducible CPU runs, small graph
OUT = Path(__file__).resolve().parent / f'HeteroGAT_clean_{TARGET}_{TRAIN_RATIO}.json'
FROM = ('Group', 'from', 'Country')
TO = ('Country', 'to', 'Group')


def load_graph():
    with GraphDatabase.driver(os.getenv('NEO4J_URI', 'bolt://localhost:7687'),
                              auth=(os.getenv('NEO4J_USER', 'neo4j'), os.environ['NEO4J_PASSWORD'])) as driver:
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


def split_graph(ng, nc, f, t, seed):
    rng = random.Random(seed)
    observed = f | t
    targets = sorted(observed if TARGET == 'association' else f)
    if len(targets) < 2 or not 0 < TRAIN_RATIO < 1:
        raise ValueError('Insufficient targets or invalid train ratio.')
    rng.shuffle(targets)
    cut = int(len(targets)*TRAIN_RATIO)
    if not 0 < cut < len(targets):
        raise ValueError('Empty train or test split.')
    train, test = set(targets[:cut]), set(targets[cut:])
    # Remove held-out pairs from BOTH relations, regardless of direction.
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
    # Degree counts only from the retained directed relationships.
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
            TO: GATv2Conv((1,1), HIDDEN_DIM, heads=1, add_self_loops=False),
        }, aggr='sum')
        self.group_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)
        self.country_lin = torch.nn.Linear(HIDDEN_DIM,HIDDEN_DIM)

    def forward(self, data):
        z = self.conv(data.x_dict, data.edge_index_dict)
        return {'Group':self.group_lin(z['Group']), 'Country':self.country_lin(z['Country'])}


def logits(z, edges):
    g,c = edges
    return (z['Group'][g]*z['Country'][c]).sum(dim=1)


def run(ng,nc,f,t,seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    data, (trp,trn,tep,ten), counts = split_graph(ng,nc,f,t,seed)
    model = GATLinkPredictor().to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    for epoch in range(1,EPOCHS+1):
        model.train()
        optimizer.zero_grad()
        z = model(data)
        loss = -F.logsigmoid(logits(z,trp)).mean() - F.logsigmoid(-logits(z,trn)).mean()
        loss.backward()
        optimizer.step()
        if epoch % 20 == 0:
            print(f'Seed {seed} | Epoch {epoch:3d} | Train loss {loss.item():.4f}')
    model.eval()
    with torch.no_grad():
        z = model(data)
        scores = torch.cat([logits(z,tep),logits(z,ten)]).sigmoid().cpu().numpy()
    y = np.r_[np.ones(tep.shape[1]),np.zeros(ten.shape[1])]
    pred = (scores >= THRESHOLD).astype(int)
    metrics = dict(AUC=roc_auc_score(y,scores), Accuracy=accuracy_score(y,pred),
                   Precision=precision_score(y,pred,zero_division=0),
                   Recall=recall_score(y,pred,zero_division=0), F1=f1_score(y,pred,zero_division=0))
    tn,fp,fn,tp = confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(seed=seed, counts=counts, metrics=metrics,
                confusion=dict(TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp)),
                split={k:v.T.cpu().tolist() for k,v in zip(('train_pos','train_neg','test_pos','test_neg'),(trp,trn,tep,ten))})


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    ng,nc,f,t = load_graph()
    graph = dict(groups=ng,countries=nc,from_edges=len(f),to_edges=len(t),
                 unique_pairs=len(f|t),overlapping_pairs=len(f&t))
    print('Graph:',graph)
    results=[]
    for seed in SEEDS:
        result=run(ng,nc,f,t,seed)
        results.append(result)
        print(result['counts'],result['metrics'])
    summary={k:{'mean':float(np.mean([r['metrics'][k] for r in results])),
                'std':float(np.std([r['metrics'][k] for r in results],ddof=0))}
             for k in results[0]['metrics']}
    payload=dict(graph=graph,config=dict(target=TARGET,train_ratio=TRAIN_RATIO,seeds=SEEDS,
                hidden_dim=HIDDEN_DIM,gnn_layers=1,heads=1,epochs=EPOCHS,lr=LR,
                weight_decay=WEIGHT_DECAY,threshold=THRESHOLD,negative_ratio=1.0,
                device=str(DEVICE),torch_version=torch.__version__),runs=results,summary=summary)
    OUT.write_text(json.dumps(payload,indent=2),encoding='utf-8')
    for k,v in summary.items(): print(f"{k}: {v['mean']:.4f} ± {v['std']:.4f}")
    print('Saved:',OUT)

if __name__=='__main__':
    main()
