# Research code supplement

This archive combines the supplied original research pipeline and the recovered model comparison scripts. No original dataset, database dump or experimental outputs are included.

## Layout
- pipeline/: original collection, preprocessing, extraction, grouping and graph construction scripts. HeteroGAT.py here constructs a graph; it is not a GAT training script.
- experiments/: revised heterogeneous GAT/GCN/SAGE, homogeneous GAT/GCN/SAGE and Node2Vec RF/MLP comparisons.
- legacy/: historical model scripts, retained for provenance only; do not use to reproduce final results.

Install dependencies with pip install -r requirements.txt. Set NEO4J_PASSWORD before running graph scripts. MongoDB host is configurable through MONGODB_HOST (defaults to localhost). Collection endpoints were redacted and collection scripts are not ready for live execution. Input CSVs and reference lookup files are not supplied.

## Experiments
From experiments/, run TrainingRatioExperiment.py for the three heterogeneous models at 0.7, 0.8 and 0.9 training ratios; Homogeneous_clean.py and Node2Vec_clean.py for comparison baselines. These use threshold 0.6. HeteroGAT_clean.py is a standalone variant with threshold 0.5. A populated Neo4j database with Group/Country nodes and from/to edges is required. Do not publish output split indices without disclosure review.

## Limitations
The original group.py uses bert-base-uncased CLS embeddings, not verified Sentence-BERT. The exact final grouping implementation must be checked against the manuscript. Historical scripts may contain leakage and are not final comparison implementations; the historical GCN-named script actually uses SAGEConv. No real-data execution or dependency version validation was performed. All included Python files passed syntax parsing only.
