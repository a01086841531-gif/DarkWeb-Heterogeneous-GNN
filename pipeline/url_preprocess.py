import pandas as pd

# 파일 읽기
df1 = pd.read_csv('Ahmia_AboutUS+FAQS+Shipping+Contact+ContactUS.csv', encoding='utf-8')

# 필요한 열 선택
text = df1.iloc[:, 0]
url1 = df1.iloc[:, 2]
url2 = df1.iloc[:, 6]
url3 = df1.iloc[:, 8]

# 각 행에 대해 조건을 확인하고 URL을 업데이트
for i in range(len(text)):
    if pd.isna(url1[i]) or url1[i] == '':
        if pd.isna(url2[i]) or url2[i] == '':
            df1.iloc[i, 2] = url3[i]
            df1.iloc[i, 8] = ''
        else:
            df1.iloc[i, 2] = url2[i]
            df1.iloc[i, 6] = ''

# 결과를 새로운 CSV 파일로 저장
df1.to_csv('Ahmia_AboutUS+FAQS+Shipping+Contact+ContactUS.csv', index=False, encoding='utf-8')
