from pymongo import MongoClient
from neo4j import GraphDatabase

# 1. Neo4j 연결
driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', __import__('os').environ['NEO4J_PASSWORD']))
session = driver.session()

# 2. MongoDB 연결
client = MongoClient(host='localhost', port=27017)
db = client['Darkweb_Gruoping2']
dw = db.idf_url5

# 3. 그룹 리스트 추출
groups = list(dw.aggregate([
    {"$group": {"_id": "$group"}}
]))

# 4. 그룹별 대표 URL 저장
group_url = dict()
for group in groups:
    group_name = group['_id']
    url_doc = dw.find_one({"group": group_name})
    if url_doc:
        group_url[group_name] = url_doc.get('url', 'unknown')

# 5. Neo4j 초기화
def clear():
    q = "MATCH (n) DETACH DELETE n"
    session.run(q)
    print("Neo4j cleared.")

clear()

# 6. 데이터 삽입
for group in groups:
    group_name = group['_id']
    docs = list(dw.find({'group': group_name}))

    for doc in docs:
        url = doc.get('url', '')
        email = doc.get('email', 'not found')
        tele = doc.get('tele', 'not found')
        phone = doc.get('phone', 'not found')
        from_country = doc.get('from_country', 'not found')
        to_country = doc.get('to_country', 'not found')

        if ['not found', 'not found'] != [from_country, to_country]:
            # Idf 처리
            idfs = [email, tele, phone]
            has_idf = False

            for idf in idfs:
                if idf != "not found":
                    has_idf = True
                    for idf_split in str(idf).split('@@@@'):
                        if idf_split.strip():
                            q = (
                                f'MERGE (u:Url {{Url: "{url}"}}) '
                                f'MERGE (i:Idf {{Idf: "{idf_split}"}}) '
                                f'MERGE (u)-[:spread]->(i)'
                            )
                            session.run(q)

            # Idf가 없고, 그룹 대표 url과 다르면 identical 연결
            if not has_idf and url != group_url.get(group_name, ''):
                rep_url = group_url.get(group_name, '')
                q = (
                    f'MERGE (u1:Url {{Url: "{url}"}}) '
                    f'MERGE (u2:Url {{Url: "{rep_url}"}}) '
                    f'MERGE (u1)-[:identical]->(u2)'
                )
                session.run(q)

            # from_country 처리
            if from_country != 'not found':
                for f in str(from_country).split('@@@@'):
                    if f.strip():
                        q = (
                            f'MERGE (u:Url {{Url: "{url}"}}) '
                            f'MERGE (c:Country {{Country: "{f}"}}) '
                            f'MERGE (u)-[:from]->(c)'
                        )
                        session.run(q)

            # to_country 처리
            if to_country != 'not found':
                for t in str(to_country).split('@@@@'):
                    if t.strip():
                        q = (
                            f'MERGE (u:Url {{Url: "{url}"}}) '
                            f'MERGE (c:Country {{Country: "{t}"}}) '
                            f'MERGE (c)-[:to]->(u)'
                        )
                        session.run(q)

print("Neo4j node 생성 완료.")


# === (기존 코드 이어서) =========================================
# 학습 루프 끝난 뒤 또는 검증 직후에 실행할 예측→Neo4j 기록 함수 추가
from math import ceil

def write_predictions_to_neo4j(z_dict, url_element_ids, country_element_ids,
                               top_k=3, min_score=0.50, batch_size=1000):
    """
    z_dict: {'Url': tensor [num_url, d], 'Country': tensor [num_country, d]}
    url_element_ids, country_element_ids: elementId 문자열 리스트 (url_nodes, country_nodes)
    top_k: 각 Url마다 상위 K개 Country로 prediction 간선 생성
    min_score: 간선 생성 최소 점수(시그모이드 후)
    batch_size: Neo4j MERGE 배치 크기
    """
    # 점수 행렬 (Url x Country): 내적 → 시그모이드
    Zu = z_dict['Url']          # [U, d]
    Zc = z_dict['Country']      # [C, d]
    with torch.no_grad():
        scores = torch.matmul(Zu, Zc.t()).sigmoid()   # [U, C]

    # 각 Url별 상위 K 인덱스와 점수 추출
    topk_scores, topk_idx = torch.topk(scores, k=min(top_k, scores.size(1)), dim=1)

    # Neo4j에 기록할 (uid, cid, score) 수집
    triples = []
    U = scores.size(0)
    for u in range(U):
        for j in range(topk_idx.size(1)):
            c = int(topk_idx[u, j])
            sc = float(topk_scores[u, j])
            if sc >= min_score:
                triples.append({
                    "uid": url_element_ids[u],
                    "cid": country_element_ids[c],
                    "score": sc
                })

    print(f"[Neo4j] 생성할 prediction 간선 후보: {len(triples)}개 (top_k={top_k}, min_score={min_score})")

    if not triples:
        return

    # 배치로 MERGE
    with driver.session() as session:
        for i in range(0, len(triples), batch_size):
            batch = triples[i:i+batch_size]
            session.run(
                """
                UNWIND $rows AS row
                MATCH (u) WHERE elementId(u) = row.uid
                MATCH (c) WHERE elementId(c) = row.cid
                MERGE (u)-[r:prediction]->(c)
                SET r.score = row.score
                """,
                rows=batch
            )
    print("[Neo4j] prediction 간선 기록 완료.")

# === 학습 종료 후 또는 원하는 시점에 실행 =======================
model.eval()
with torch.no_grad():
    z_final = model(data.x_dict, data.edge_index_dict)

# url_nodes, country_nodes는 elementId 리스트(위에서 만든 것)
write_predictions_to_neo4j(
    z_dict=z_final,
    url_element_ids=url_nodes,
    country_element_ids=country_nodes,
    top_k=3,          # 필요에 맞게 조절
    min_score=0.60,   # 필요에 맞게 조절
    batch_size=1000
)
