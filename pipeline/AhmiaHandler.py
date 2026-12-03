from TorConnect import TorConnect

import requests
from bs4 import BeautifulSoup

class AhmiaHandler(TorConnect):
    def Get(self, url):
        try:
            response = super().Get(url)
            if response:
                response.raise_for_status()                  # HTTP 오류가 발생하면 예외를 발생시킴
            return response
        except requests.exceptions.HTTPError as err:
            #print(f"HTTP error occurred: {err}")
            return None
        except requests.exceptions.RequestException as err:
            #print(f"An error occurred: {err}")
            return None
        
    def Check_Tor_Connection(self):
        try:
            response = self.Get("https://httpbin.org/ip")
            if response is None:
                print("Failed to establish Tor connection.")
                return False
            response.raise_for_status()
            print("Tor connection is established. Your IP address (through Tor):", response.json()["origin"])
            return True
        except requests.exceptions.RequestException:
            print("Failed to establish Tor connection.")
            return False
        
    def Search_by_Ahmia(self, Q):
        url = "http://REDACTED.onion/search/?q="
        search_url = url + Q
        try:
            response = self.Get(search_url)
            if response is None:
                return None
            return response
        except:
            return None
    
    def Get_Page_URL(self, response):
        result = set()

        soup = BeautifulSoup(response.text, "html.parser")
        linkList = soup.select("h4 > a")
        for link in linkList:
            href = link.get('href')
            href = href.split("redirect_url=")
            href = href[1]
            result.add(href)

        print("총", len(result), '개 수집됨')
        return list(result)
    
    def Get_Page_title(self, response):
        result = set()

        soup = BeautifulSoup(response.text, "html.parser")
        titleList = soup.select("h4 > a")
        for lists in titleList:
            title = lists.stripped_strings
            result.add(title)

        return list(result)
    
    def check_url_state(self, url):  # 입력된 다크웹 URL의 상태를 가져옴. 1번 리턴 값 -> url상태 2번 리턴값 -> 해당 url의 html 문서 해당 메소드는 전달 인자가 2개라서 2개의 변수에 넣어줘야함
        try:
            response = super().Get(url)
            if response is None:
                return None, None
            else:
                status = response.status_code
                return str(status), response.text

        except Exception as E:
            print("ERR in check_address_state > ", end="")
            print(E)
            return None, None
        
    def Find_Korean(self, text):
        for char in text:
            if '가' <= char <= '힣':
                return True
        return False



if __name__ == "__main__":
    #tor_connection1 = AhmiaHandler()
    #tor_connection2 = AhmiaHandler()
    #print("Singleton >", tor_connection1 is tor_connection2)  # True

    tor_connection = AhmiaHandler()
    tor_connection.Check_Tor_Connection()
    word = str(input("검색어 > "))
    response = tor_connection.Search_by_Ahmia(word)
    url_result = tor_connection.Get_Page_URL(response)

    for url in url_result:
        print(url)