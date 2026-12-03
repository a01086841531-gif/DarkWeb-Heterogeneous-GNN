from neo4j import GraphDatabase
import torch
import torch.nn.functional as F
from torch_geometric.data import HeteroData
from torch_geometric.nn import SAGEConv, HeteroConv
from sklearn.metrics import roc_auc_score
import numpy as np
import networkx as nx
import random
from sklearn.metrics import (
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

# --- Load graph from Neo4j --- #
driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', __import__('os').environ['NEO4J_PASSWORD']))

def load_graph():
    G = nx.DiGraph()
    with driver.session() as session:
        result = session.run("""
            MATCH (u:Group)-[:from]->(c:Country)
            RETURN elementId(u) AS uid, elementId(c) AS cid, 'from' AS rel
            UNION
            MATCH (c:Country)-[:to]->(u:Group)
            RETURN elementId(u) AS uid, elementId(c) AS cid, 'to' AS rel
        """)
        for record in result:
            uid = record['uid']
            cid = record['cid']
            rel = record['rel']
            G.add_node(uid, type='Group')
            G.add_node(cid, type='Country')
            if rel == 'from':
                G.add_edge(uid, cid, type='from')
            else:
                G.add_edge(cid, uid, type='to')
    return G

G = load_graph()

url_nodes = [n for n, d in G.nodes(data=True) if d['type'] == 'Group']
country_nodes = [n for n, d in G.nodes(data=True) if d['type'] == 'Country']

url_id_map = {nid: i for i, nid in enumerate(url_nodes)}
country_id_map = {nid: i for i, nid in enumerate(country_nodes)}

def get_node_features(node_list):
    return torch.tensor([[G.degree(n)] for n in node_list], dtype=torch.float)

# edge index 구성
from_edges = [(url_id_map[u], country_id_map[v]) for u, v, d in G.edges(data=True) if d['type'] == 'from']
to_edges = [(country_id_map[u], url_id_map[v]) for u, v, d in G.edges(data=True) if d['type'] == 'to']

data = HeteroData()
data['Group'].x = get_node_features(url_nodes)
data['Country'].x = get_node_features(country_nodes)
data["Group", "from", "Country"].edge_index = torch.tensor(from_edges, dtype=torch.long).t().contiguous()
data["Country", "to", "Group"].edge_index = torch.tensor(to_edges, dtype=torch.long).t().contiguous()

# Train / Test split
#######################################################################
def split_edges(edge_index, ratio=0.7):
    num_edges = edge_index.size(1)
    perm = torch.randperm(num_edges)
    train_idx = perm[:int(num_edges * ratio)]
    test_idx = perm[int(num_edges * ratio):]
    return edge_index[:, train_idx], edge_index[:, test_idx]

pos_edge_index = data["Group", "from", "Country"].edge_index
train_edges, test_edges = split_edges(pos_edge_index)

# Model 정의
class GNNLinkPredictor(torch.nn.Module):
    def __init__(self, hidden_dim, out_dim):
        super().__init__()
        self.conv1 = HeteroConv({
            ("Group", "from", "Country"): SAGEConv((-1, -1), hidden_dim),
            ("Country", "to", "Group"): SAGEConv((-1, -1), hidden_dim),
        }, aggr='sum')
        self.url_lin = torch.nn.Linear(hidden_dim, out_dim)
        self.country_lin = torch.nn.Linear(hidden_dim, out_dim)

    def forward(self, x_dict, edge_index_dict):
        x_dict = self.conv1(x_dict, edge_index_dict)
        x_dict['Group'] = self.url_lin(x_dict['Group'])
        x_dict['Country'] = self.country_lin(x_dict['Country'])
        return x_dict

# 학습
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
model = GNNLinkPredictor(hidden_dim=32, out_dim=32).to(device)
data = data.to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=0.005, weight_decay=5e-4)

def get_scores(z_dict, edges, neg_ratio=1.0):
    src, dst = edges
    pos_score = (z_dict['Group'][src] * z_dict['Country'][dst]).sum(dim=1)

    num_neg = int(len(src) * neg_ratio)
    neg_src = src[torch.randint(0, len(src), (num_neg,), device=device)]
    neg_dst = torch.randint(0, z_dict['Country'].size(0), (num_neg,), device=device)
    neg_score = (z_dict['Group'][neg_src] * z_dict['Country'][neg_dst]).sum(dim=1)

    return pos_score.sigmoid(), neg_score.sigmoid()

def evaluate_metrics(pos_score, neg_score, threshold=0.5):
    y_true = torch.cat([
        torch.ones_like(pos_score),
        torch.zeros_like(neg_score)
    ]).cpu().numpy()

    y_score = torch.cat([pos_score, neg_score]).cpu().numpy()
    y_pred = (y_score >= threshold).astype(int)

    metrics = {
        "AUC": roc_auc_score(y_true, y_score),
        "Accuracy": accuracy_score(y_true, y_pred),
        "Precision": precision_score(y_true, y_pred, zero_division=0),
        "Recall": recall_score(y_true, y_pred, zero_division=0),
        "F1": f1_score(y_true, y_pred, zero_division=0)
    }
    return metrics

# 학습 루프
for epoch in range(1, 101):
    model.train()
    optimizer.zero_grad()
    z_dict = model(data.x_dict, data.edge_index_dict)

    src, dst = train_edges
    pos_z = (z_dict['Group'][src] * z_dict['Country'][dst]).sum(dim=1)
    neg_dst = torch.randint(0, z_dict['Country'].size(0), (dst.size(0),), device=device)
    neg_z = (z_dict['Group'][src] * z_dict['Country'][neg_dst]).sum(dim=1)

    loss = -F.logsigmoid(pos_z).mean() - F.logsigmoid(-neg_z).mean()
    loss.backward()
    optimizer.step()

    if epoch % 10 == 0:
        model.eval()
        with torch.no_grad():
            z_dict = model(data.x_dict, data.edge_index_dict)
            src, dst = test_edges

            pos_score, neg_score = get_scores(z_dict, (src, dst))
            metrics = evaluate_metrics(pos_score, neg_score)

            print(
                f"Epoch {epoch:3d} | "
                f"Loss: {loss:.4f} | "
                f"AUC: {metrics['AUC']:.4f} | "
                f"Acc: {metrics['Accuracy']:.4f} | "
                f"Prec: {metrics['Precision']:.4f} | "
                f"Recall: {metrics['Recall']:.4f} | "
                f"F1: {metrics['F1']:.4f}"
            )

import json

with open("HeterogeneousGNN_result.json", "a") as f:
    json.dump(metrics, f, indent=4)

with open("result.json", "w") as f:
    json.dump(metrics, f, indent=4)