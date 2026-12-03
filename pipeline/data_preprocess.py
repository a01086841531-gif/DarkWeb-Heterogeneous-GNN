import pandas as pd

# 파일 읽기
df_aboutus = pd.read_csv('AboutUs_Ahmia.csv', encoding='MacRoman')
df_faqs = pd.read_csv('FAQS_Ahmia.csv', encoding='MacRoman')
df_shipping = pd.read_csv('Shipping_Ahmia.csv', encoding='MacRoman')
df_contact = pd.read_csv('contact_Ahmia.csv', encoding='utf-8')
df_contactUS = pd.read_csv('contactUS_Ahmia.csv', encoding='utf-8')

# 텍스트 열 선택 및 공백 제거
aboutus_texts = df_aboutus.iloc[:, 4].astype(str).str.strip()
faqs_texts = df_faqs.iloc[:, 4].astype(str).str.strip()
shipping_texts = df_shipping.iloc[:, 4].astype(str).str.strip()
contact_texts = df_contact.iloc[:, 4].astype(str).str.strip()
contactUS_texts = df_contactUS.iloc[:, 4].astype(str).str.strip()

# 'keyword' 열 추가
df_aboutus['keyword'] = ''
df_faqs['keyword'] = ''
df_shipping['keyword'] = ''
df_contact['keyword'] = ''
df_contactUS['keyword'] = ''

# 'no response' 및 "Can't find div" 및 빈 문자열 제외 후 'keyword' 열 업데이트
df_aboutus_filtered = df_aboutus[(aboutus_texts != "no response") & (aboutus_texts != "Can't find div") & (aboutus_texts != "") & (~aboutus_texts.isnull())].copy()
df_aboutus_filtered['keyword'] = 'about us'

df_faqs_filtered = df_faqs[(faqs_texts != "no response") & (faqs_texts != "Can't find div") & (faqs_texts != "") & (~faqs_texts.isnull())].copy()
df_faqs_filtered['keyword'] = 'FAQS'

df_shipping_filtered = df_shipping[(shipping_texts != "no response") & (shipping_texts != "Can't find div") & (shipping_texts != "") & (~shipping_texts.isnull())].copy()
df_shipping_filtered['keyword'] = 'shipping'

df_contact_filtered = df_contact[(contact_texts != "no response") & (contact_texts != "Can't find div") & (contact_texts != "") & (~contact_texts.isnull())].copy()
df_contact_filtered['keyword'] = 'contact'

df_contactUS_filtered = df_contactUS[(contactUS_texts != "no response") & (contactUS_texts != "Can't find div") & (contactUS_texts != "") & (~contactUS_texts.isnull())].copy()
df_contactUS_filtered['keyword'] = 'contact us'

# 세 데이터프레임 병합
df_combined = pd.concat([df_aboutus_filtered, df_faqs_filtered, df_shipping_filtered, df_contact_filtered, df_contactUS_filtered])

# 병합된 데이터프레임 출력 (디버깅 목적)
print("Combined DataFrame:\n", df_combined.head())

# 결과를 새로운 CSV 파일로 저장
df_combined.to_csv('Ahmia_AboutUS+FAQS+Shipping+Contact+ContactUS.csv', index=False, encoding='utf-8')
