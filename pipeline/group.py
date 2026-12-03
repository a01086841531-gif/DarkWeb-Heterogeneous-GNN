import os
from functools import lru_cache

# Reconstructed semantic matching stage; not the recovered original experiment.
SIMILARITY_THRESHOLD = 0.95
import pandas as pd
import torch
import numpy as np
from transformers import BertModel, BertTokenizer
from sklearn.metrics.pairwise import cosine_similarity
from urllib.parse import urlparse

# -----------------------------
# 0) 설정 (모델 / 디바이스)
# -----------------------------
model_name = "bert-base-uncased"
tokenizer = BertTokenizer.from_pretrained(model_name)
model = BertModel.from_pretrained(model_name)
model.eval()  # 평가 모드

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)

# -----------------------------
# 1) 유틸 함수
# -----------------------------
@lru_cache(maxsize=8192)
def get_bert_embedding(text: str) -> np.ndarray:
    """문자열 text를 BERT [CLS] 임베딩(1, hidden_size)으로 반환"""
    text = "" if text is None else str(text)
    inputs = tokenizer(
        text,
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=128,
    )
    # 모델/입력 디바이스 정렬
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with torch.no_grad():
        outputs = model(**inputs)
    # CLS 토큰의 hidden state
    cls = outputs.last_hidden_state[:, 0, :].detach().cpu().numpy()  # (1, H)
    return cls

def calculate_similarity(text1: str, text2: str) -> float:
    """두 문장의 코사인 유사도 (-1~1)"""
    emb1 = get_bert_embedding(text1)
    emb2 = get_bert_embedding(text2)
    sim = cosine_similarity(emb1, emb2)
    return float(sim[0, 0])

def get_domain(url: str) -> str:
    url = "" if url is None else str(url)
    return urlparse(url).netloc

# -----------------------------
# 2) 데이터 로드
# -----------------------------
# CSV 인코딩은 필요에 따라 변경하세요.
df = pd.read_csv("4.(Phone)Ahmia_text.csv", encoding="utf-8")

# 결측치 방지용 기본값 설정
df = df.fillna("not found")

# 컬럼 인덱스가 고정되어 있다면 iloc 그대로 사용
url_column = df.iloc[:, 3]
keyword_column = df.iloc[:, 5]
text_column = df.iloc[:, 6]
email_column = df.iloc[:, 7]
tele_column = df.iloc[:, 8]
day_column = df.iloc[:, 9]
from_column = df.iloc[:, 10]
to_column = df.iloc[:, 11]
method_column = df.iloc[:, 12]
so_on_column = df.iloc[:, 13]
transaction_column = df.iloc[:, 14]
from_country_column = df.iloc[:, 15]
to_contry_column = df.iloc[:, 16]
phone_column = df.iloc[:, 17]

# -----------------------------
# 3) 그룹핑용 상태 변수
# -----------------------------
group_counter = 0
groups = dict()          # { group_id(str): set(identifiers) }
idens_url = dict()       # { group_id(str): set(urls with ',' instead of '.') }
group_texts = []         # index == group_id(int)와 매칭되도록 저장
document = []            # CSV로 저장할 레코드들

visited = [0 for _ in range(len(df))]

# -----------------------------
# 4) 1차 패스: 도메인/식별자/텍스트 유사도로 그룹 생성
# -----------------------------
for i in range(len(df)):
    print(f"Processing index: {i}")
    identifiers = [email_column[i], tele_column[i], phone_column[i]]
    flag = 0
    idf_group = None  # 문자열로 관리할 예정

    # (a) 도메인 기반 매칭 (앞 5글자 비교)
    domain1 = get_domain(url_column[i])[:5]
    for key, domain_set in idens_url.items():
        for dom in domain_set:
            domain2 = get_domain(dom.replace(',', '.'))[:5]
            if domain1 and domain1 == domain2:
                flag = 1
                idf_group = key  # str
                break
        if flag == 1:
            break

    # (c) 식별자(이메일/텔레그램/전화)로 그룹 병합/매칭
    for idfs in identifiers:
        if flag > 0:
            break
        if idfs != "not found":
            idf_list = str(idfs).split("@@@@")
            for idf in idf_list:
                if flag == 1:
                    # 이미 idf_group이 정해져 있다면 병합 로직 (원본과 유사하게 유지)
                    for key, value_set in list(groups.items()):
                        if idf in value_set and key != idf_group:
                            # 그룹 병합
                            idens_url[idf_group].update(idens_url.get(key, set()))
                            groups[idf_group].update(groups.get(key, set()))
                            # 정리
                            if key in idens_url: del idens_url[key]
                            if key in groups: del groups[key]
                            break
                    break
                else:
                    if len(groups) > 0:
                        for key, value_set in groups.items():
                            if idf in value_set:
                                flag = 1
                                idf_group = key  # str
                                break
                        if flag == 1:
                            break

    # (c2) Semantic matching against active group representatives.
    text = str(text_column[i]).strip()
    if flag == 0 and text and text.lower() != "not found":
        best_group, best_score = None, -1.0
        for key in groups:
            representative = str(group_texts[int(key)]).strip()
            if not representative or representative.lower() == "not found":
                continue
            score = calculate_similarity(text, representative)
            if score > best_score:
                best_group, best_score = key, score
        if best_group is not None and best_score >= SIMILARITY_THRESHOLD:
            flag = 1
            idf_group = best_group

    # (d) 새로운 그룹 생성
    if flag == 0:
        idf_group = str(group_counter)
        group_texts.append(text_column[i])  # 새 그룹 대표 텍스트 저장
        group_counter += 1
        groups[idf_group] = set()

    # 그룹별 URL 저장 준비
    if idf_group not in idens_url:
        idens_url[idf_group] = set()
    idens_url[idf_group].add(url_column[i].replace('.', ','))

    # 해당 row의 식별자들을 그룹에 기록
    for idfs in identifiers:
        if idfs != "not found":
            idf_list = str(idfs).split("@@@@")
            for idf in idf_list:
                if len(idf) > 0:
                    if idf_group not in groups:
                        groups[idf_group] = set()
                    groups[idf_group].add(idf)
                    if idf_group not in idens_url:
                        idens_url[idf_group] = set()
                    idens_url[idf_group].add(url_column[i].replace('.', ','))

    # 문서 기록
    visited[i] = 1 if flag > 0 else 0
    if flag > 0:
        doc = {
            "id": i,
            "url": url_column[i],
            "keyword": keyword_column[i],
            "A_text": text_column[i],
            "email": email_column[i],
            "tele": tele_column[i],
            "day": day_column[i],
            "from_text": from_column[i],
            "to_text": to_column[i],
            "method_text": method_column[i],
            "so_on_text": so_on_column[i],
            "transaction_text": transaction_column[i],
            "from_country": from_country_column[i],
            "to_country": to_contry_column[i],
            "phone": phone_column[i],
            "group": str(idf_group),
        }
        document.append(doc)


# -----------------------------
# 5) CSV로 저장 (document 그대로)
# -----------------------------
doc_df = pd.DataFrame(document)
out_path = "5.(group)Ahmia_text.csv"
doc_df.to_csv(out_path, index=False, encoding="utf-8-sig")
print(f"CSV 저장 완료! 파일: {out_path} | 총 {len(doc_df)}개 레코드")
print(f"Total Groups Created: {group_counter}")