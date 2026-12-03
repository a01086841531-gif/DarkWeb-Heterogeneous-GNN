import pandas as pd
from nltk.tokenize import sent_tokenize

df1 = pd.read_csv("2.(shipping)Ahmia_text.csv", encoding = "utf-8")
df_country = pd.read_csv("worldwide city/worldcities.csv", encoding='utf-8')
df2 = pd.read_csv("none.csv", encoding = "ascii")

from_columns = df1.iloc[:, 7]
to_columns = df1.iloc[:, 8]
country_column = df_country.iloc[:, 4]
iso2_column = df_country.iloc[:,5]
iso3_column = df_country.iloc[:, 6]
city_column = df_country.iloc[:, 1]

Country_list = []
country_list = []
COUNTRY_list = []
iso2_list = []
iso3_list = []
city_list = []
City_list = []
CITY_list = []

for country in country_column:
    Country_list.append(f" {country}")
    country_list.append(f" {country.lower()}")
    COUNTRY_list.append(f" {country.upper()}")

for iso2 in iso2_column:
    iso2_list.append(f" {iso2}")

for iso3 in iso3_column:
    iso3_list.append(f" {iso3}")

q=0
remove_city = ['We', 'Of', 'Can', 'Buy', 'Bank', 'An', 'Time', 'So', 'Real', 'Usa', 'Made', 'Most', 'At', 'As', 'Come', 'Po', 'Deal', 'Central', 'Progress']
remove_iso2 = [" FR", " MD", " PG", " GE"]
remove_iso3 = [" FRO"]
iso2_addition = [' EU', ' UK']
Country_addition = ['Europe', 'England']
worldWide = [' World', ' world', ' WORLD']

k=0
#iso2 추가
for iso2 in iso2_addition:
    iso2_list.append(iso2)
    Country_list.append(Country_addition[k])
    country_list.append(Country_addition[k].lower())
    COUNTRY_list.append(Country_addition[k].upper())
    k+=1

for city in city_column:
    if city in remove_city:
        Country_list.pop(q)
        country_list.pop(q)
        COUNTRY_list.pop(q)
        iso2_list.pop(q)
        iso3_list.pop(q)
    else:
        City_list.append(f" {city} ")
        city_list.append(f" {str(city).lower()} ")
        CITY_list.append(f" {str(city).upper()} ")

    q+=1

for z in range(len(iso2_list) - 1, -1, -1):
    if iso2_list[z] in remove_iso2:
        Country_list.pop(z)
        country_list.pop(z)
        COUNTRY_list.pop(z)
        City_list.pop(z)
        city_list.pop(z)
        CITY_list.pop(z)
        iso2_list.pop(z)
        iso3_list.pop(z)

# iso3 기준으로 항목 제거
for z in range(len(iso3_list) - 1, -1, -1):
    if iso3_list[z] in remove_iso3:
        Country_list.pop(z)
        country_list.pop(z)
        COUNTRY_list.pop(z)
        City_list.pop(z)
        city_list.pop(z)
        CITY_list.pop(z)
        iso2_list.pop(z)
        iso3_list.pop(z)

country_list.append(f' france')
Country_list.append(f' France')
COUNTRY_list.append(f' FRANCE')

from_keyword = [' from ', ' From ', ' FROM ',
                ' locate', ' Locate', ' LOCATE']

to_keyword = [' to ', ' To ', ' TO ']

i = 0
for text in from_columns:
    from_location = []
    split_text = text.split("@@@@")
    
    for text in split_text:
        txts = sent_tokenize(text)
        for txt in txts:
        # from_keyword가 있는지 확인
            from_index = 0  # 기본값
            for rom in from_keyword:
                if rom in txt:
                    from_index = txt.index(rom)
                    break

            # to_keyword 탐색 및 인덱스 추출
            to_index = len(txt)  # 기본값
            for to in to_keyword:
                if to in txt[from_index:]:
                    to_index = txt.index(to, from_index)
                    break  # 첫 번째 매칭된 키워드 사용

            # 슬라이스된 텍스트 추출
            extracted_txt = txt[:to_index]

            # 매칭 로직 수행
            for country in country_list:
                if country in extracted_txt:
                    index = country_list.index(country)
                    from_location.append(f'{Country_list[index]}')

            for country in Country_list:
                if country in extracted_txt:
                    from_location.append(f'{country}')

            for country in COUNTRY_list:
                if country in extracted_txt:
                    index = COUNTRY_list.index(country)
                    from_location.append(f'{Country_list[index]}')

            for iso2 in iso2_list:
                if iso2 in extracted_txt:
                    index = iso2_list.index(iso2)
                    from_location.append(f'{Country_list[index]}')

            for iso3 in iso3_list:
                if iso3 in extracted_txt:
                    index = iso3_list.index(iso3)
                    from_location.append(f'{Country_list[index]}')

            for city in city_list:
                if city in extracted_txt:
                    index = city_list.index(city)
                    from_location.append(f'city:{City_list[index]}')
                    from_location.append(f'{Country_list[index]}')

            for city in City_list:
                if city in extracted_txt:
                    index = City_list.index(city)
                    from_location.append(f'city:{city}')
                    from_location.append(f'{Country_list[index]}')

            for city in CITY_list:
                if city in extracted_txt:
                    index = CITY_list.index(city)
                    from_location.append(f'city:{city}')
                    from_location.append(f'{Country_list[index]}')

            for world in worldWide:
                if world in extracted_txt:
                    from_location.append("World wide")

    # 중복 제거 및 결과 저장
    from_location = list(set(from_location))

    from_text = "@@@@".join(from_location) if from_location else "not found"
    df1.at[i, 'from_location_keyword'] = from_text

    print(f"Processed row {i}")
    i += 1

i=0

for text in to_columns:
    to_location = list()
    to_location = []
    split_text = text.split("@@@@")
    for text in split_text:
        txts = sent_tokenize(text)
        for txt in txts:
            for to in to_keyword:
                to_index = len(txt)
                try:
                    # rom이 있는 경우의 인덱스 추출
                    to_index = txt.index(to)
                except ValueError:
                    # rom이 없을 경우 해당 루프 건너뜀
                    to_index = len(txt)
                    continue

                txt = txt[:]
                for country in country_list:
                    if country in txt:
                        index = country_list.index(country)
                        to_location.append(f'{Country_list[index]}')
                
                for country in Country_list:
                    if country in txt:
                        to_location.append(f'{country}')
            

                for country in COUNTRY_list:
                    if country in txt:
                        index = COUNTRY_list.index(country)
                        to_location.append(f'{Country_list[index]}')

                for iso2 in iso2_list:
                    if iso2 in txt:
                        index = txt.index(iso2)
                        index_iso2 = iso2_list.index(iso2)
                        if len(txt) >= index + 2:
                            if txt[index+1].isalpha() == False:
                                to_location.append(f'{Country_list[index_iso2]}')
                            
                        else:

                            to_location.append(f'iso2; {iso2}')
                

                for iso3 in iso3_list:
                    if iso3 in txt:
                        index = txt.index(iso3)
                        index_iso3 = iso3_list.index(iso3)
                        if len(txt) >= index + 3:
                            if txt[index+3].isalpha() == False:
                                to_location.append(f'{Country_list[index_iso3]}')
                                
                        else:
                            to_location.append(f'{Country_list[index_iso3]}')
                            

                for city in city_list:
                    if city in txt:
                        index = city_list.index(city)
                        to_location.append(f'city:{City_list[index]}')
                        to_location.append(f'{Country_list[index]}')
                        

                for city in City_list:
                    if city in txt:
                        to_location.append(f'city:{city}')
                        index_city = City_list.index(city)
                        to_location.append(f'{Country_list[index_city]}')
                    

                for city in CITY_list:
                    if city in txt:
                        index = CITY_list.index(city)
                        to_location.append(f'city:{city}')
                        to_location.append(f'{Country_list[index]}')
                

                for world in worldWide:
                    if world in txt:
                        to_location.append("World wide")

    to_location = list(set(to_location))

    to_text = ""

    if len(to_location) > 0:
        for f in to_location:
            to_text += f + "@@@@"
    else:
        to_text = "not found"

    df1.at[i, 'to_location_keyword'] = to_text

    print(i)

    i += 1

df1.to_csv("3.(country)Ahmia_text.csv", encoding="utf-8-sig")