import pandas as pd

df = pd.read_csv('Ahmia_text.csv', encoding='utf-8')
df_basic = pd.read_csv('basic.csv', encoding='utf-8')

url_column = df.iloc[:, 1]
engine_column = df.iloc[:, 2]
keyword_column = df.iloc[:, 3]
text_column = df.iloc[:, 4]

duplicate = []

i=0

for url in url_column:
    if url not in duplicate:
        duplicate.append(url)
        index = url.index(".onion")
        df_basic.at[i, "url"] = url[:index+6]
        df_basic.at[i, "engine"] = engine_column[i]
        df_basic.at[i, "keyword"] = keyword_column[i]
        df_basic.at[i, "main_text"] = text_column[i]
        i += 1

df_basic = df_basic.loc[:, ~df_basic.columns.str.contains('^Unnamed')]

df_basic.to_csv('(duplicated)Ahmia_text.csv', encoding='utf-8')