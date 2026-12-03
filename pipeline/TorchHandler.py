from TorConnect import TorConnect

import requests
from bs4 import BeautifulSoup
import re

class TorchHandler(TorConnect):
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
        
    def Get_Torch_Token(self): #토치 전용
        url = "http://REDACTED.onion/cgi-bin/omega/omega"
        response = super().Get(url)
        if response is None:
            return None
        soup = BeautifulSoup(response.text, "html.parser")
        val = soup.find_all('input')
        value = val.pop()
        token = value.get('value')
        return token

    def Search_by_Torch(self, P, page="", DEFAULTOP="and", DB="default", FMT="query", xDB="default", xFILTERS=".~~"):  #토치 전용
        url = "http://REDACTED.onion/cgi-bin/omega/omega"
        tkn = self.Get_Torch_Token()
        search = f'''?P={P}&DEFAULTOP={DEFAULTOP}&[={page}&DB={DB}&FMT={FMT}&xDB={xDB}&xFILTERS={xFILTERS}&tkn={tkn}'''
        search_url = url + search
        return super().Get(search_url)
    
    def Get_Page_URL(self, response):
        result = []
        titles = []
        soup = BeautifulSoup(response.text, "html.parser")
        linkList = soup.select("td > a")
        for link in linkList:
            href = link.get('href')
            result.append(href)
        return result
    
    def Get_Number_of_Page(self, search_word):  #(토치 전용) 토치는 한 페이지에 10개의 URL을 포함하고 있다.
        response = self.Search_by_Torch(search_word)
        if response is None:
            return None
        soup = BeautifulSoup(response.text, "html.parser")
        html_text = soup.select("body")
        split_html = re.split('Term frequencies', str(html_text[0]))
        page = re.split(':', split_html[1])
        page = re.split('\n', page[2])
        page = page[0].replace(',','')
        page = int(page)

        if page % 10 == 0:
            page = page//10
        else:
            page = page//10 + 1

        return page
    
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
    tor_connection1 = TorchHandler()
    tor_connection2 = TorchHandler()
    print("Singleton >", tor_connection1 is tor_connection2)  # True

    tor_connection = TorchHandler()
    tor_connection.Check_Tor_Connection()
    response = tor_connection.Get("http://REDACTED.onion/cgi-bin/omega/omega")
    #print(response.text)