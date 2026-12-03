import pandas as pd
from nltk.tokenize import sent_tokenize
import re

# 데이터 불러오기
df = pd.read_csv("(duplicated)Ahmia_text.csv", encoding="utf-8", index_col=None)
df2 = pd.read_csv("none.csv", encoding='ascii', index_col=None)

# 필요한 열 미리 생성
df['email address'] = ""
df['teleID'] = ""
df['day'] = ""

# 키워드 리스트 정의
emailTele_keywords = ['@', 'tele:', 'Tele:', 'TELE:', 'tele :', 'Tele :', "TELE :"]
day_keywords = ["-"]

# 리스트 초기화
i = 0
for text in df.iloc[:, 4]:  # texts 열에 해당
    email_list = []
    tele_list = []
    day_list = []

    # 텍스트 분할
    split_texts = str(text).split(")*)#")
    split_texts1 = re.split(r"[.!?\\]", str(split_texts))
    split_texts2 = str(split_texts1).split(" ")

    # 이메일 및 텔레그램 ID 추출
    for split_text in split_texts:
        for keyword in emailTele_keywords:
            if keyword in split_text:
                if ':' in split_text:
                    index = split_text.index(':')
                    if '.' in split_text:
                        email_list.append(split_text)
                    else:
                        tele_list.append(split_text)
                else:
                    if '.' in split_text:
                        email_list.append(split_text)
                    else:
                        tele_list.append(split_text)

    # 시간 관련 키워드 추출
    #for split_text in split_texts1:
        #for keyword in day_keywords:
            #if keyword in split_text:
                #day_list.append(split_text)

    for split_text in split_texts1:
        p = re.compile(r'\b\d{1,3}-\d{1,3}\b')
        if p.search(split_text) != None:
            day_list.append(split_text)
            

    # 중복 제거
    email_list = list(set(email_list))
    tele_list = list(set(tele_list))
    day_list = list(set(day_list))

    # 결과 텍스트 병합
    email_text = "@@@@".join(email_list) if email_list else "not found"
    tele_text = "@@@@".join(tele_list) if tele_list else "not found"
    day_text = "@@@@".join(day_list) if day_list else "not found"

    # URL 수정
    #url = df.iloc[i, 1]  # urls 열에 해당
    #if 'onion' in str(url):
     #   index_ = url.index('onion')
     #   url = url[:index_+5]

    # df2에 값 할당
    #df.at[i, 'keyword'] = df.iloc[i, 4]  # keyword_1 열에 해당
    #df.at[i, 'url'] = url
    df.at[i, 'email address'] = email_text
    df.at[i, 'teleID'] = tele_text
    df.at[i, 'day'] = day_text

    print(f"Processing row {i}")
    i += 1

for v in range(100):
    if f'Unnamed: {v}' in df.columns:
        df = df.drop(columns=[f'Unnamed: {v}'])

# 결과 저장
df.to_csv("1.(Email+Tele+Day)Ahmia_text.csv", encoding='utf-8-sig', index=False)
