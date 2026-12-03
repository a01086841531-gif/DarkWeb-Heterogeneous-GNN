import pandas as pd
import re

# CSV 파일 읽기
df = pd.read_csv("3.(country)Ahmia_text.csv", encoding='iso-8859-1')
df_phone = pd.read_csv("phone/Country_2-3_Digits_Codes.csv", encoding='utf-8')

# 텍스트가 있는 열과 국가 정보 열 선택
texts = df.iloc[:, 4]
from_column = df.iloc[:, 13]
country_column = df_phone.iloc[:, 0]
dialing_column = df_phone.iloc[:, 4]

# 국가 및 다이얼링 코드 리스트 생성
country_list = country_column.tolist()
dialing_list = [f'+{dialing}' for dialing in dialing_column]

# 전화번호 패턴 정의
us_number_patterns = [
    re.compile(r'\b[1-9]\d{2}-\d{3}-\d{4}\b'),
    re.compile(r'\(\d{3}\)\s\d{3}-\d{4}'),
    re.compile(r'\b[1-9]\d{2}\s\d{3}\s\d{4}\b'),
    re.compile(r'\b[1-9]\d{2}\.\d{3}\.\d{4}\b'),
    re.compile(r'\b\s*(?:\+?(\d{1,3}))?[-. (]*(\d{3})[-. )]*(\d{3})[-. ]*(\d{4})(?: *x(\d+))?\s*\b')
]
kr_number = re.compile(r'(\+82\s?1[0-9]-?\d{3,4}-?\d{4})|(\b01[0-9]-?\d{3,4}-?\d{4}\b)|(\b0[2-6][0-4]?-?\d{3,4}-?\d{4}\b)')
uk_number = re.compile(r'(\+44\s?7\d{3}\s?\d{6})|(\+44\s?(\d{2,5})\s?\d{3,4}\s?\d{3,4})|(\b07\d{3}\s?\d{6}\b)|(\b0\d{2,5}\s?\d{3,4}\s?\d{3,4}\b)')
au_number = re.compile(r'(\+61\s?4\d{2}\s?\d{3}\s?\d{3})|(\+61\s?([2378]\d)\s?\d{4}\s?\d{4})|(\b04\d{2}\s?\d{3}\s?\d{3}\b)|(\b0[2378]\d\s?\d{4}\s?\d{4}\b)')
ru_number = re.compile(r'\+7\s?\(?\d{3}\)?\s?\d{3}[-.\s]?\d{2}[-.\s]?\d{2}')

patterns = us_number_patterns + [kr_number, uk_number, au_number, ru_number]

# 각 텍스트에 대해 전화번호 찾기 및 업데이트
for i, text in enumerate(texts):
    # 전화번호 리스트와 from_list 초기화
    phone_list = []
    from_list = str(from_column[i]).split('@@@@')

    # 특정 구분자로 텍스트 분할
    split_texts = str(text).split(")*)#")

    for split_text in split_texts:
        # 전화번호 패턴에 맞는 번호 추출
        for pattern in patterns:
            matches = pattern.findall(split_text)
            for match in matches:
                if isinstance(match, tuple):
                    formatted_number = '-'.join(filter(None, match))
                    phone_list.append(formatted_number)
                else:
                    phone_list.append(match)

        # 다이얼링 코드가 포함된 경우 해당 국가 추가
        for dialing, country in zip(dialing_list, country_list):
            if dialing in split_text:
                from_list.append(country)

    # 중복 제거 및 @@@@로 구분하여 연결
    phone_list = '@@@@'.join(set(phone_list)) if phone_list else "not found"
    from_list = '@@@@'.join(set(from_list)) if from_list else "not found"

    # DataFrame 업데이트
    df.at[i, 'phone'] = phone_list
    df.at[i, 'from_location_keyword'] = from_list

    print(f"Processed row {i}")

# 수정된 DataFrame을 CSV 파일로 저장
df.to_csv("4.(phone)Ahmia_text.csv", encoding='utf-8-sig', index=False)
