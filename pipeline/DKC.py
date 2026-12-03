from TorchHandler import TorchHandler
from MongoDBHandler import MongoDBHandler
from AhmiaHandler import AhmiaHandler
import hashlib
import concurrent.futures
import time
import subprocess
import re
import pandas as pd

def make_filtered_html_tag(html):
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

def find_crypto_addresses(text):
    patterns = {
        'Bitcoin': r'\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b|\bbc1[a-zA-HJ-NP-Z0-9]{39,59}\b',
        'Ethereum': r'\b0x[a-fA-F0-9]{40}\b',
        'Litecoin': r'\b[L3][a-km-zA-HJ-NP-Z1-9]{26,33}\b',
        'Ripple': r'\br[a-zA-HJ-NP-Z0-9]{24,34}\b',
        'Bitcoin Cash': r'\bbitcoincash:(?:[pqrz][a-zA-HJ-NP-Z0-9]{41})\b',
        'Dogecoin': r'\bD{1}[5-9A-HJ-NP-U]{1}[1-9A-HJ-NP-Za-km-z]{32}\b',
        'Monero': r'\b4[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b|\b8[0-9AB][1-9A-HJ-NP-Za-km-z]{93}\b'
    }

    addresses = {}
    
    for currency, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches:
            addresses[currency] = list(set(matches))
    
    return addresses

def Make_DarkWeb_Data(response_text, href):
    tags = make_filtered_html_tag(response_text)
    md5_hash = hashlib.md5()
    md5_hash.update(tags.encode('utf-8'))
    md5_digest = md5_hash.hexdigest()
    tags_hash = md5_digest.upper()

    crypto_wallet_address = find_crypto_addresses(response_text)

    url = href.split(".onion")
    domain = url[0] + ".onion"
    return domain, tags_hash, crypto_wallet_address

def process_torch(word, start_page = 1):
    inner_page = start_page
    try:
        total_page = torch_connection.Get_Number_of_Page(word)
        if total_page is None:
            subprocess.run('sudo service tor restart', shell=True, check=True)
            time.sleep(3)
            #torch_connection.Close_Tor_Proxy()
            torch_connection.Set_Tor_Proxy()
            process_torch(word, inner_page)

        if start_page > total_page:
            return
        
        i = 0
        url_list = []

        for n in range(start_page, total_page + 1):
            inner_page = n
            print(f"word > {word} Page : {inner_page} / {total_page}")

            response = torch_connection.Search_by_Torch(word, inner_page)
            if response is None:
                continue

            urls = torch_connection.Get_Page_URL(response)

            for url in urls:
                #status, response_text = torch_connection.check_url_state(url)

                #if my_mongo.dose_url_exist(url):
                #    continue
                #if response_text is None:
                #    continue

                #domain, tags_hash, crypto_wallet_address = Make_DarkWeb_Data(response_text, url)
                #my_mongo.insert_data(url, status, search_engine, search_word, domain, response_text, tags_hash, crypto_wallet_address,)
                #my_mongo.create_empty_data(url, "torch", word)
                #df.at[i, "url"] = url
                #df.at[i, "engine"] = "Torch"
                #df.at[i, "keyword"] = word
                url_list.append(url)
                url_list = list(set(url_list))

            #for title in titles:
                #df.at[j, "aboutUS_title"] = title
                #j += 1

        df = pd.read_csv('basic.csv')

        for index in range(len(url_list)):
            df.at[index, "url"] = url_list[index]
            df.at[index, "engine"] = "Torch"
            df.at[index, "keyword"] = word

        key = word.split[' '][0]
        df.to_csv(f'Torch({key})_url.csv', encoding='utf-8')


    except IndexError as e:
        print(word, "< 에 대한 결과가 없습니다. / E:", e)
        
    except Exception as E:
        time.sleep(3)
        print(word, "ERR in torch_process > ", E)
        check_conn = torch_connection.Check_Tor_Connection()
        if check_conn:
            process_torch(word, inner_page)
        else:
            subprocess.run('sudo service tor restart', shell=True, check=True)
            time.sleep(3)
            #torch_connection.Close_Tor_Proxy()
            torch_connection.Set_Tor_Proxy()
            process_torch(word, inner_page)

def process_ahmia(word):
    try:
        ahmia_response = ahmia_connection.Search_by_Ahmia(word)
        if ahmia_response is None:
            subprocess.run('sudo service tor restart', shell=True, check=True)
            time.sleep(3)
            #torch_connection.Close_Tor_Proxy()
            torch_connection.Set_Tor_Proxy()
            process_ahmia(word)

        urls = ahmia_connection.Get_Page_URL(ahmia_response)
        if len(urls) == 6:
            print("검색 결과가 없을 확율이 높습니다.")

        #titles = ahmia_connection.Get_Page_title(ahmia_response)

        df = pd.read_csv('basic.csv')
        df1 = pd.read_csv('Ahmia_url.csv', encoding='utf-8')
        print(word)
        print(len(df1))
        
        i = len(df1)-1

        for url in urls:
            #print(url, '< 수집 중..')
            #status, response_text = ahmia_connection.check_url_state(url)
            
            #if status is None:
            #    status = ''
            #if response_text is None:
            #    response_text = ''
            #if my_mongo.dose_url_exist(url):
            #    continue

            #domain, tags_hash, crypto_wallet_address = Make_DarkWeb_Data(response_text, url)
            #my_mongo.insert_data(url, status, search_engine, search_word, domain, response_text, tags_hash, crypto_wallet_address,)
            #my_mongo.create_empty_data(url, "ahmia", word)
            df1.at[i, "url"] = url
            df1.at[i, "engine"] = "Ahmia"
            df1.at[i, "keyword"] = word
            i += 1

        df1.to_csv('Ahmia_url.csv', encoding= 'utf-8')


    except Exception as E:
        time.sleep(3)
        print(word, "ERR in ahmia_process > ", E)
        check_conn = torch_connection.Check_Tor_Connection()
        if check_conn:
            process_ahmia(word)
        else:
            subprocess.run('sudo service tor restart', shell=True, check=True)
            time.sleep(3)
            #torch_connection.Close_Tor_Pr1y()
            torch_connection.Set_Tor_Proxy()
            process_ahmia(word)
        

if __name__ == "__main__":
    my_mongo = MongoDBHandler(__import__("os").getenv("MONGODB_HOST", "localhost"), 27017, "JinGu")
    my_mongo.set_collection("Child")

    torch_connection = TorchHandler()
    ahmia_connection = AhmiaHandler()

    print("사용할 검색 엔진 >> 1. torch / 2. ahmia")
    search_engine =  2 #int(input("검색 엔진 > "))

    print("검색어를 입력해 주세요. (검색어가 여러개일때는 /를 이용해 구분해주세요.)")
    search_words = str(input("검색 단어 > "))
    search_words = search_words.split('/')

    basic_words = ['about us','faqs','shipping','contact','contact us']
    search_word = ''
    for word in search_words:
        for drug in basic_words:
            search_word += f'{word} {drug}/'

    search_word = search_word.split('/')
    print(">", search_words)

    if search_engine == 1:
        with concurrent.futures.ThreadPoolExecutor() as executer:
            executer.map(process_torch, search_words)
    else:
        with concurrent.futures.ThreadPoolExecutor() as executer:
            executer.map(process_ahmia, search_words)


print("DarkWebCrawler.py End")

'''
drugs/candy/marijuana/cocaine/porn/money/casino/cash/betting/crypto/bitcoin/deal/card/cards/hacking/hack/gun/knives/missiles/weapons/hitman/poisoning/slavery/sextortion/lolita/child/pretty/mylovechan/myloveboard/thumbnailed/wonderland
'''