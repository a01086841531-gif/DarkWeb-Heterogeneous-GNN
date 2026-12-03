import pandas as pd
import nltk
from nltk.tokenize import word_tokenize
from nltk.tag import pos_tag

# 파일 읽기
df = pd.read_csv('1.(Email+Tele+Day)Ahmia_text.csv', encoding='utf-8-sig')
df_country = pd.read_csv('worldwide city/worldcities.csv', encoding='utf-8')
df2 = pd.read_csv("none.csv", encoding='ascii')

# 필요한 컬럼 추출
from_column = df.iloc[:, 3]
country_column = df_country.iloc[:, 4]
iso2_column = df_country.iloc[:, 5]
iso3_column = df_country.iloc[:, 6]
city_column = df_country.iloc[:, 1]

# 키워드 설정
ship_keyword = [' ship', ' Ship', ' SHIP',
                ' arrive', ' Arrive', ' ARRIVE',
                ' deliver', ' Deliver', ' DELIVER']

from_keyword = [' from ', ' From ', ' FROM ',
                ' locate', ' Locate', ' LOCATE']

to_keyword = [' to ', ' To ', ' TO ']

method_keyword = [' in', ' In', ' IN',
                    ' via ', ' VIA ', ' Via ',
                      ' like ', ' Like ', ' LIKE ']

transaction_keyword = ['receive', 'Receive', 'Recieve',
                       ' buy ', ' Buy ', ' BUY ',
                        'accept', 'Accept', 'ACCEPT',
                        ' gift ', ' Gift ', ' GIFT ',
                        'cash', 'Cash', 'CASH']

world_keyword = ['world']

day_keyword = ['day']

# 위치 탐색 함수
def find_location(text, columns):
    for column in columns:
        if type(column) == str:
            column = f" {column} "
            if column in text:
                location.append(column)
                from_location_list.append(text)

# 메인 처리
location = []
from_location_list = []

i = 0
for text in from_column:
    location = []
    from_location_list = []
    transaction_list = []
    to_location_list = []
    so_on_ship_list = []
    method_list = []

    # 텍스트 분할
    split_texts = str(text).split(")*)#")
    split_texts1 = str(split_texts).split(".")
    split_texts1 = str(split_texts1).split(",")
    split_texts1 = str(split_texts1).split("!")
    split_texts1 = str(split_texts1).split("?")
    split_texts1 = str(split_texts1).split('\\')

    q=0
    # 각 텍스트 조각에 대해 처리
    for split_text in split_texts1:
        for ship in ship_keyword:
            if ship in split_text:
                for keyword in from_keyword:
                    index = split_text.index(f'{ship}')
                    if keyword in split_text[index:]:
                        from_location_list.append(split_text)

                    if split_text[-1] == ':':
                        q = split_texts1.index(split_text)
                        from_location_list.append(split_text)
                        from_location_list.append(split_texts1[q+1])

                for keyword in to_keyword:
                    index = split_text.index(f'{ship}')
                    if keyword in split_text[index:]:
                       to_location_list.append(split_text)
                    
                    if split_text[-1] == ':':
                        q = split_texts1.index(split_text)
                        to_location_list.append(split_text)
                        to_location_list.append(split_texts1[q+1])

                for keyword in method_keyword:
                    index = split_text.index(f'{ship}')
                    if keyword in split_text[index:]:
                        method_list.append(split_text)

                    if split_text[-1] == ':':
                        method_list.append(split_text)
                        method_list.append(split_texts1[q])

                if split_text not in from_location_list:
                    if split_text not in to_location_list:
                        if split_text not in method_list:
                            so_on_ship_list.append(split_text)

        for transaction in transaction_keyword:
            if transaction in split_text:
                transaction_list.append(split_text)
 
    # 중복 제거
    from_location_list = list(set(from_location_list))
    to_location_list = list(set(to_location_list))
    method_list = list(set(method_list))
    so_on_ship_list = list(set(so_on_ship_list))
    transaction_list = list(set(transaction_list))

    # 위치와 문장 처리
    location_text = "@@@@".join(location) if location else "not found"
    from_location_text = "@@@@".join(from_location_list) if from_location_list else "not found"
    to_location_text = "@@@@".join(to_location_list) if to_location_list else "not found"
    method_text = "@@@@".join(method_list) if method_list else "not found"
    so_on_ship_text = "@@@@".join(so_on_ship_list) if so_on_ship_list else "not found"
    transaction_text = "@@@@".join(transaction_list) if transaction_list else "not found"

    # df2에 값 저장
    df.at[i, 'from_location'] = from_location_text
    df.at[i, 'to_location'] = to_location_text
    df.at[i, 'method'] = method_text
    df.at[i, 'so_on_ship'] = so_on_ship_text
    df.at[i, 'transaction'] = transaction_text

    print(i)
    i += 1

# 파일 저장
df = df.loc[:, ~df.columns.str.contains('^Unnamed')]
df.to_csv("2.(shipping)Ahmia_text.csv", encoding='utf-8-sig', index=False)