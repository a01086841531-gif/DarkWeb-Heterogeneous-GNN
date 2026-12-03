import os, json, random
from getpass import getpass
from pathlib import Path
import numpy as np
import torch
from neo4j import GraphDatabase
from sklearn.metrics import roc_auc_score, accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
TRAIN_RATIO=.9
SEEDS=[42,43,44,45,46]
HIDDEN_DIM=32
EPOCHS=100
LR=.005
WEIGHT_DECAY=5e-4
THRESHOLD=.6
TARGET='association'

def load_graph():
    password=os.getenv('NEO4J_PASSWORD') or getpass('Neo4j password: ')
    with GraphDatabase.driver('bolt://localhost:7687',auth=('neo4j',password)) as driver:
        with driver.session() as session:
            rows=list(session.run('''MATCH (g:Group)-[:from]->(c:Country)
            RETURN elementId(g) AS gid, elementId(c) AS cid, 'from' AS rel
            UNION
            MATCH (c:Country)-[:to]->(g:Group)
            RETURN elementId(g) AS gid, elementId(c) AS cid, 'to' AS rel'''))
    if not rows: raise ValueError('No Group–Country relationships found.')
    groups=sorted({r['gid'] for r in rows}); countries=sorted({r['cid'] for r in rows})
    gi={n:i for i,n in enumerate(groups)}; ci={n:i for i,n in enumerate(countries)}
    f={(gi[r['gid']],ci[r['cid']]) for r in rows if r['rel']=='from'}
    t={(gi[r['gid']],ci[r['cid']]) for r in rows if r['rel']=='to'}
    return len(groups),len(countries),f,t

def edge_tensor(pairs):
    return torch.tensor(sorted(pairs),dtype=torch.long).reshape(-1,2).T.contiguous()

def split_graph(ng,nc,f,t,seed):
    rng=random.Random(seed); observed=f|t; targets=sorted(observed)
    rng.shuffle(targets); cut=int(len(targets)*TRAIN_RATIO)
    if not 0<cut<len(targets): raise ValueError('Empty split')
    train,test=set(targets[:cut]),set(targets[cut:]); tf,tt=f-test,t-test
    pool=[(g,c) for g in range(ng) for c in range(nc) if (g,c) not in observed]
    negatives=rng.sample(pool,len(train)+len(test))
    tn,en=set(negatives[:len(train)]),set(negatives[len(train):])
    assert not train&test and not (tf|tt)&test
    assert not tn&en and not (tn|en)&observed
    x=torch.zeros(ng+nc,1)
    for rel in (tf,tt):
        for g,c in rel: x[g,0]+=1; x[ng+c,0]+=1
    edges=edge_tensor({(g,ng+c) for g,c in tf}|{(ng+c,g) for g,c in tt})
    split={k:edge_tensor(p) for k,p in zip(('train_pos','train_neg','test_pos','test_neg'),(train,tn,test,en))}
    counts=dict(train_positive=len(train),test_positive=len(test),train_negative=len(tn),test_negative=len(en),message_from=len(tf),message_to=len(tt),isolated_groups=int((x[:ng]==0).sum()),isolated_countries=int((x[ng:]==0).sum()))
    return x,edges,split,counts

def seed_all(seed):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)

def evaluate(scores,split,counts,seed):
    y=np.r_[np.ones(split['test_pos'].shape[1]),np.zeros(split['test_neg'].shape[1])]
    pred=(scores>=THRESHOLD).astype(int)
    metrics=dict(AUC=roc_auc_score(y,scores),Accuracy=accuracy_score(y,pred),Precision=precision_score(y,pred,zero_division=0),Recall=recall_score(y,pred,zero_division=0),F1=f1_score(y,pred,zero_division=0))
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(seed=seed,counts=counts,metrics=metrics,confusion=dict(TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp)),split={k:v.T.tolist() for k,v in split.items()})

def save(name,graph,results,extra):
    summary={k:dict(mean=float(np.mean([r['metrics'][k] for r in results])),std=float(np.std([r['metrics'][k] for r in results],ddof=0))) for k in results[0]['metrics']}
    config=dict(model=name,target=TARGET,train_ratio=TRAIN_RATIO,seeds=SEEDS,hidden_dim=HIDDEN_DIM,threshold=THRESHOLD,negative_ratio=1.0,device='cpu',torch_version=torch.__version__)
    config.update(extra)
    out=Path(__file__).resolve().parent/f'{name}_clean_{TARGET}_{TRAIN_RATIO}.json'
    out.write_text(json.dumps(dict(graph=graph,config=config,runs=results,summary=summary),indent=2),encoding='utf-8')
    print('\n'+name)
    for k,v in summary.items(): print(f"{k}: {v['mean']:.4f} ± {v['std']:.4f}")
    print('Saved:',out)

def prepare():
    torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
    ng,nc,f,t=load_graph()
    graph=dict(groups=ng,countries=nc,from_edges=len(f),to_edges=len(t),unique_pairs=len(f|t),overlapping_pairs=len(f&t))
    print('Graph:',graph)
    return ng,nc,f,t,graph
