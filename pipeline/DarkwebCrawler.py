from MongoDBHandler import MongoDBHandler
from bson import ObjectId
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from TorConnect import TorConnect
import concurrent.futures
import hashlib
import re

def make_filtered_html_tag(html): # html 테그 해쉬를 통해서 같은 사이트 찾을 수 있음.
    tags = ""
    flag = False
    for c in str(html):
        if c == '<':
            flag = True
        if flag == True:
            tags += c
        if c == '>':
            flag = False

    filtered = ""
    flag = True
    for index in tags:
        if index == ' ':
            flag = False
        if index == '>':
            flag = True
        if flag:
            filtered += index

    return filtered

def find_crypto_addresses(text): # 코인 찾기
    patterns = {
        'Bitcoin': r'\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b|\bbc1[a-zA-HJ-NP-Z0-9]{39,59}\b',          #가장 유명한 비트코인
        'Ethereum': r'\b0x[a-fA-F0-9]{40}\b',                                                       #가장 유명한 비트코인 2
        'Litecoin': r'\b[L3][a-km-zA-HJ-NP-Z1-9]{26,33}\b',                                         #
        'Ripple': r'\br[a-zA-HJ-NP-Z0-9]{24,34}\b',                                                 #실제 암호화폐 거래에서는 리플이 자주 사용된다고 함.
        'Bitcoin Cash': r'\bbitcoincash:(?:[pqrz][a-zA-HJ-NP-Z0-9]{41})\b',                         #
        'Dogecoin': r'\bD{1}[5-9A-HJ-NP-U]{1}[1-9A-HJ-NP-Za-km-z]{32}\b',                           #일론머스크의 최애 코인
        'Monero': r'\b4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b|\b8[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b'      #익명성이 아주 뛰어난 코인(옛날에 범죄에 자주 사용됬다고 함.)
    }

    addresses = {}
    
    for currency, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches:
            addresses[currency] = list(set(matches))
    
    return addresses

def make_darkWeb_data(response_text, href):
    tags = make_filtered_html_tag(response_text)
    md5_hash = hashlib.md5()
    md5_hash.update(tags.encode('utf-8'))
    md5_digest = md5_hash.hexdigest()
    tags_hash = md5_digest.upper()

    crypto_wallet_address = find_crypto_addresses(response_text)

    url = href.split(".onion")
    domain = url[0] + ".onion"
    return domain, tags_hash, crypto_wallet_address

def find_inner_url(url, response_text):
    try:
        soup = BeautifulSoup(response_text, 'html.parser')
        links = [a.get('href') for a in soup.find_all('a', href=True)]

        internal_links = []
        external_links = []
        base_url = urlparse(url).scheme + "://" + urlparse(url).netloc
        
        for link in links:
            full_url = urljoin(url, link)
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                internal_links.append(full_url)
            else:
                # .onion 도메인만 수집하도록 조건 추가
                if '.onion' in urlparse(full_url).netloc:
                    external_links.append(full_url)

        internal_links = list(set(internal_links))
        external_links = list(set(external_links))

        return internal_links, external_links

    except Exception as E:
        print("ERR in >", url, "<", E)
        return [], []

def time_now():
    current_datetime = datetime.now()
    time_now = current_datetime.strftime("%Y.%m.%d %H:%M")
    return time_now

def process_url(data, my_mongo, tor):
    url = data['url']
    url_status = data['url_status']

    print(" >", url, "collecting..")

    if url_status != '':
        return

    try:
        status, response_text = tor.check_url_state(url)
        if response_text is None:
            status = "connection_error"
            response_text = ''

        domain, tags_hash, crypto_wallet_address = make_darkWeb_data(response_text, url)
        my_mongo.collection.update_one(
            {'_id': ObjectId(str(data['_id']))},
            {
                "$set": {
                    'url_status': status,
                    'domain': domain,
                    'html': response_text,
                    'tags_hash': tags_hash,
                    'crypto_wallet_address': crypto_wallet_address
                },
                "$push": {
                    'update_at': time_now()
                }
            }
        )

        internal_links, external_links = find_inner_url(url, response_text)
        for in_url in internal_links:
            my_mongo.create_empty_data(in_url, url + " " + "internal_links", "")
        for ex_url in external_links:
            my_mongo.create_empty_data(ex_url, url + " " + "external_links", "")
        
    except Exception as E:
        print("ERR in >", url, "<", E)


if __name__ == "__main__":
    my_mongo = MongoDBHandler(__import__("os").getenv("MONGODB_HOST", "localhost"), 27017, "JinGu")
    my_mongo.set_collection("Child")

    tor = TorConnect()

    break_flag = True
    while break_flag:
        allData = my_mongo.collection.find()
        with concurrent.futures.ThreadPoolExecutor(max_workers=32) as executor:
            # 각 URL을 병렬로 처리합니다
            futures = [executor.submit(process_url, data, my_mongo, tor) for data in allData]
            # 모든 작업이 완료될 때까지 기다립니다
            concurrent.futures.wait(futures)

        break_flag = True