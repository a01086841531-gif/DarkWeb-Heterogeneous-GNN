from pymongo import MongoClient
from datetime import datetime

class MongoDBHandler: #몽고 디비 핸들러
    def __init__(self, host='localhost', port=27017, database_name='DarkWeb'):
        # MongoDB 서버에 연결
        self.client = MongoClient(f'mongodb://{host}:{port}/')
        # 데이터베이스 선택 (없으면 자동으로 생성됨)
        self.db = self.client[database_name]
        self.collection = None

    def set_collection(self, collection_name): # 몽고디비에 데이터베이스를 선택하고 선택된 데이터베이스 안에 컬랙션이라는 것을 만들 수 있음 데이터베이스는 서비스 전체, 컬랙션은 유저 목록, 상품 종류 이런거임.
        self.collection = self.db[collection_name]
    
    def dose_url_exist(self, href):
        existing_doc = self.collection.find_one({"url": href})

        if existing_doc:
            return True
        else:
            return False
    
    def time_now(self):
        current_datetime = datetime.now()
        time_now = current_datetime.strftime("%Y.%m.%d %H:%M")
        return time_now
    
    def DUTA_Create_Document(self, href, is_checked, html_text, html_sequense_text, main_crime_type, sub_crime_type, time_now):
        data = {
            'url': href,
            'is_checked': is_checked,
            'html_text': html_text,
            'html_sequense_text': html_sequense_text,
            'main_crime_type': main_crime_type,
            'sub_crime_type': sub_crime_type,
            'create_at': time_now,
            'update_at': time_now,
            'updated_date_list': [time_now]
        }
        self.collection.insert_one(data)
    
    def DUTA_Insert_Document(self, href, is_checked, html_text, html_sequense_text, main_crime_type, sub_crime_type):
        time_now = self.time_now()

        # 기존 데이터 가져오기
        existing_doc = self.dose_url_exist(href)

        if existing_doc: #기존에 데이터가 존재하는지 안하는지 확인
            pass
        else:
            self.DUTA_Create_Document(href, is_checked, html_text, html_sequense_text, main_crime_type, sub_crime_type, time_now)

    def insert_data(self, href, status, search_engine, search_word, domain, html, tags_hash, crypto_wallet_address):
        time_now = self.time_now()
        existing_doc = self.dose_url_exist(href)

        if existing_doc:
            self.update_data(href, status, search_engine, search_word, domain, html, tags_hash, crypto_wallet_address, time_now)
        else:
            self.create_data(href, status, search_engine, search_word, domain, html, tags_hash, crypto_wallet_address, time_now)
    
    def create_data(self, href, status, search_engine, search_word, domain, html, tags_hash, crypto_wallet_address, time_now):
        data = {
            'url': href,
            'url_status': status,
            'search_engine': [search_engine],
            'search_word': [search_word],
            'domain': domain,
            'html': html,
            'tags_hash': tags_hash,
            'crypto_wallet_address': crypto_wallet_address,
            'create_at': time_now,
            'update_at': [time_now]
        }
        self.collection.insert_one(data)
    
    def update_data(self, href, status, search_engine, search_word, domain, html, tags_hash, crypto_wallet_address, time_now):
        self.collection.update_one(
            {"url": href},
            {
                "$set": {
                    'url_status': status,
                    'domain': domain,
                    'html': html,
                    'tags_hash': tags_hash,
                    'crypto_wallet_address': crypto_wallet_address
                },
                "$push": {
                    'search_engine': search_engine,
                    'search_word': search_word,
                    'update_at': time_now
                }
            }
        )
    
    def create_empty_data(self, href, search_engine, search_word):
        time_now = self.time_now()

        existing_doc = self.dose_url_exist(href)

        if existing_doc:
            pass
        else:
            url = href.split(".onion")
            domain = url[0] + ".onion"
            data = {
                'url': href,
                'url_status': '',
                'search_engine': [search_engine],
                'search_word': [search_word],
                'domain': domain,
                'html': '',
                'tags_hash': '',
                'crypto_wallet_address': {},
                'create_at': time_now,
                'update_at': [time_now]
            }
            self.collection.insert_one(data)