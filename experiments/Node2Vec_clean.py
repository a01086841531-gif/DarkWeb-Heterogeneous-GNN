from experiment_common import *
import networkx as nx
from node2vec import Node2Vec
from sklearn.ensemble import RandomForestClassifier
import torch.nn as nn

class EdgeMLP(nn.Module):
    def __init__(self):
        super().__init__(); self.net=nn.Sequential(nn.Linear(2*HIDDEN_DIM,64),nn.ReLU(),nn.Dropout(.3),nn.Linear(64,32),nn.ReLU(),nn.Linear(32,1))
    def forward(self,x): return self.net(x).squeeze(1)

def main():
    ng,nc,f,t,graph=prepare(); results={'Node2Vec_RF':[],'Node2Vec_MLP':[]}
    for seed in SEEDS:
        seed_all(seed)
        _,edges,s,counts=split_graph(ng,nc,f,t,seed)
        G=nx.DiGraph(); G.add_nodes_from(range(ng+nc)); G.add_edges_from(edges.T.tolist())
        # Only training edges enter random walks. All nodes remain available.
        n2v=Node2Vec(G,dimensions=HIDDEN_DIM,walk_length=10,num_walks=10,workers=1,seed=seed,quiet=True,p=1,q=1)
        w2v=n2v.fit(window=10,min_count=1,sg=1,epochs=5,seed=seed)
        # Nodes without any training incident edges have no structural signal.
        emb=np.stack([w2v.wv[str(i)] if G.degree(i)>0 else np.zeros(HIDDEN_DIM,dtype=np.float32) for i in range(ng+nc)])
        def features(p):
            g,c=p.numpy(); return np.concatenate([emb[g],emb[ng+c]],axis=1).astype(np.float32)
        Xtr=np.concatenate([features(s[k]) for k in ('train_pos','train_neg')]); Xte=np.concatenate([features(s[k]) for k in ('test_pos','test_neg')])
        ytr=np.r_[np.ones(s['train_pos'].shape[1]),np.zeros(s['train_neg'].shape[1])]
        rf=RandomForestClassifier(n_estimators=100,random_state=seed,n_jobs=1)
        rf.fit(Xtr,ytr); scores=rf.predict_proba(Xte)[:,1]
        r=evaluate(scores,s,counts,seed); results['Node2Vec_RF'].append(r); print('RF',seed,r['metrics'])
        seed_all(seed); model=EdgeMLP(); opt=torch.optim.Adam(model.parameters(),lr=.001,weight_decay=.0001); criterion=nn.BCEWithLogitsLoss()
        xt=torch.from_numpy(Xtr); yt=torch.tensor(ytr,dtype=torch.float32)
        for epoch in range(1,51):
            model.train(); opt.zero_grad(); loss=criterion(model(xt),yt); loss.backward(); opt.step()
            if epoch%10==0: print(f'MLP | Seed {seed} | Epoch {epoch} | Loss {loss.item():.4f}')
        model.eval()
        with torch.no_grad(): scores=model(torch.from_numpy(Xte)).sigmoid().numpy()
        r=evaluate(scores,s,counts,seed); results['Node2Vec_MLP'].append(r); print('MLP',seed,r['metrics'])
    common=dict(walk_length=10,num_walks=10,window=10,workers=1,p=1,q=1,skipgram_epochs=5,edge_embedding='concat',graph='directed training only',isolated_embedding='zero')
    save('Node2Vec_RF',graph,results['Node2Vec_RF'],dict(common,n_estimators=100,max_depth=None,min_samples_leaf=1,min_samples_split=2))
    save('Node2Vec_MLP',graph,results['Node2Vec_MLP'],dict(common,epochs=50,lr=.001,weight_decay=.0001,dropout=.3,mlp_hidden=[64,32]))
if __name__=='__main__': main()
