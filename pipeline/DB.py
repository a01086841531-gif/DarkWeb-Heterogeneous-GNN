from MongoDBHandler import MongoDBHandler

from tqdm import tqdm

mongo_handler = MongoDBHandler(__import__("os").getenv("MONGODB_HOST", "localhost"), 27017, "DarkWeb")
mongo_handler.set_collection("DarkWebData")
allData = mongo_handler.collection.find({})
itemCount = mongo_handler.collection.count_documents({})

html = 0
bitcoin_address_true = 0
domain = set()

crypto_address = {}

for data in tqdm(allData, desc="Data Processing..", unit="%", total=int(itemCount)):
    if len(data["html"]) == 0:
        continue
    html += 1
    domain.add(data["domain"])
    crypto_dic = data["crypto_wallet_address"]
    if len(crypto_dic) > 0:
        bitcoin_address_true += 1
        
        for crypto_type, addresses in crypto_dic.items():
            if crypto_type not in crypto_address:
                crypto_address[crypto_type] = []
            crypto_address[crypto_type].extend(addresses)


print("::::::::::::::::::::::::")
print("수집된 페이지 수 >", html, "/ 도메인 수 >", len(domain), "\n수집된 페이지에서 비트코인 지갑주소가 존재하는 페이지 > ", bitcoin_address_true)
print("::::::::::::::::::::::::")
print("총 수집된 지갑 주소 수")
bitcoin_count = 0
for crypto_type, addresses in crypto_address.items():
    print(crypto_type, ">", len(addresses))
    bitcoin_count += len(addresses)
print("총 >", bitcoin_count)
print("::::::::::::::::::::::::")
print("총 중복 제거한 후 지갑 주소 수")
bitcoin_count = 0
for crypto_type, addresses in crypto_address.items():
    print(crypto_type, ">", len(set(addresses)))
    bitcoin_count += len(set(addresses))
print("총 >", bitcoin_count)