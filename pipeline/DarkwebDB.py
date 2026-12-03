from MongoDBHandler import MongoDBHandler

if __name__ == "__main__":
    mongo_handler = MongoDBHandler(__import__("os").getenv("MONGODB_HOST", "localhost"), 27017, "DarkWeb")
    mongo_handler.set_collection('DarkWebData')

    allData = mongo_handler.collection.find()

    unique_urls = set()
    duplicates = []

    for data in allData:
        url = data['url_status']
        print(str(url))


    '''
        if url in unique_urls:
            duplicates.append(data['_id'])
        else:
            unique_urls.add(url)

    #print(len(duplicates))

    if duplicates:
        mongo_handler.collection.delete_many({"_id": {"$in": duplicates}})
        print(f"Removed {len(duplicates)} duplicate documents.")
    else:
        print("No duplicates found.")'''