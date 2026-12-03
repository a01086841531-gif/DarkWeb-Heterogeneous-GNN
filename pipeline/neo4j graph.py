import pandas as pd
from neo4j import GraphDatabase

# ==============================
# 1) Neo4j 연결
# ==============================
driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', __import__('os').environ['NEO4J_PASSWORD']))
session = driver.session()

# ==============================
# 2) CSV 로드
# ==============================
# grouped_document.csv: 앞서 document를 DataFrame으로 저장한 파일
df = pd.read_csv('5.(group)Ahmia_text.csv', encoding='utf-8')

# 결측값 방지
df = df.fillna('not found')

# 필요한 컬럼만 존재 여부 확인 (없으면 에러)
required_cols = {'url', 'email', 'tele', 'phone', 'from_country', 'to_country', 'group'}
missing = required_cols - set(df.columns)
if missing:
    raise ValueError(f"CSV에 필요한 컬럼이 없습니다: {missing}")

# ==============================
# 3) 그룹별 대표 URL 선정 (각 group의 첫 번째 url)
# ==============================
group_url = {}
for g, gdf in df.groupby('group'):
    first_url = gdf.iloc[0]['url'] if len(gdf) > 0 else 'unknown'
    group_url[str(g)] = str(first_url)

# ==============================
# 4) Neo4j 초기화
# ==============================
def clear():
    q = "MATCH (n) DETACH DELETE n"
    session.run(q)
    print("Neo4j cleared.")

clear()

# ==============================
# 5) 유틸: 'not found' 처리 + '@@@@' 스플릿
# ==============================
def split_field(value):
    """
    'not found'는 빈 리스트, 그 외엔 '@@@@' 기준 분리하고 trim.
    """
    if value == 'not found' or value is None:
        return []
    return [x.strip() for x in str(value).split('@@@@') if x and x.strip()]

# ==============================
# 6) 삽입 루프 (CSV → Neo4j)
# ==============================
# 파라미터 바인딩을 써서 따옴표 이스케이프 문제/인젝션 우려를 줄입니다.
for g, gdf in df.groupby('group'):
    group_name = str(g)
    rep_url = group_url.get(group_name, '')

    for _, row in gdf.iterrows():
        url = str(row.get('url', ''))
        email = row.get('email', 'not found')
        tele = row.get('tele', 'not found')
        phone = row.get('phone', 'not found')
        from_country = row.get('from_country', 'not found')
        to_country = row.get('to_country', 'not found')

        # 식별자 처리 (email / tele / phone)
        idfs = split_field(email) + split_field(tele) + split_field(phone)
        has_idf = len(idfs) > 0

        # 6-1) Idf 있으면 (Url)-[:spread]->(Idf)
        for idf_val in idfs:
            session.run(
                """
                MERGE (u:Url {Url: $url})
                MERGE (i:Idf {Idf: $idf})
                MERGE (u)-[:spread]->(i)
                """,
                url=url, idf=idf_val
            )

        # 6-2) Idf가 없고, 대표 URL과 다르면 identical 연결
        if not has_idf and rep_url and url and url != rep_url:
            session.run(
                """
                MERGE (u1:Url {Url: $url1})
                MERGE (u2:Url {Url: $url2})
                MERGE (u1)-[:identical]->(u2)
                """,
                url1=url, url2=rep_url
            )

        # 6-3) from_country 처리: (Url)-[:from]->(Country)
        for f in split_field(from_country):
            session.run(
                """
                MERGE (u:Url {Url: $url})
                MERGE (c:Country {Country: $country})
                MERGE (u)-[:from]->(c)
                """,
                url=url, country=f
            )

        # 6-4) to_country 처리: (Country)-[:to]->(Url)
        for t in split_field(to_country):
            session.run(
                """
                MERGE (u:Url {Url: $url})
                MERGE (c:Country {Country: $country})
                MERGE (c)-[:to]->(u)
                """,
                url=url, country=t
            )

print("Neo4j node 생성 완료.")
session.close()
driver.close()
