import requests
import os
import pandas as pd
from bs4 import BeautifulSoup
import requests

"pip install pysocks"

class TorConnect:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls, *args, **kwargs)
            cls._instance._session = cls._instance.Set_Tor_Proxy()
        return cls._instance

    def Set_Tor_Proxy(self):
        print("Connecting to Tor network")
        session = requests.session()
        torport = 9050 # 토르 네트워크 소켓 번호
        proxies = {
            'http': f'socks5h://127.0.0.1:{torport}',
            'https': f'socks5h://127.0.0.1:{torport}'
        }
        session.proxies.update(proxies)
        return session
    
    def Close_Tor_Proxy(self):
        if self._session:
            self._session.close()  # 세션 종료
            self._session = None  # 세션 변수 초기화

    @property                   #해당 데코레이터는 속성 처럼 작동하게 된다. 이제 _instance.session을 호출하면 session()함수가 호출된다.
    def session(self):
        return self._session
    
    def Get(self, url):
        try:
            response = self.session.get(url)
            if response:
                response.raise_for_status()                     # HTTP 오류가 발생하면 예외를 발생시킴
            return response
        except requests.exceptions.HTTPError as err:
            #print(f"HTTP error occurred: {err}")
            return None
        except requests.exceptions.RequestException as err:
            #print(f"An error occurred: {err}")
            return None
        
    def check_url_state(self, url):  # 입력된 다크웹 URL의 상태를 가져옴. 1번 리턴 값 -> url상태 2번 리턴값 -> 해당 url의 html 문서 해당 메소드는 전달 인자가 2개라서 2개의 변수에 넣어줘야함
        try:
            response = self.Get(url)
            if response is None:
                return None, None
            else:
                status = response.status_code
                return str(status), response.text
                
        except Exception as E:
            print("ERR in check_address_state > ", end="")
            print(E)
            return None, None
        
def find_text(url, tor_connection1):
    response = tor_connection1.Get(url)

    all_text = ''

    if response != None:
        soup = BeautifulSoup(response.content, 'html.parser')

        page = soup.find('div')

        if page:
            texts = page.stripped_strings
            for text in texts:
                text += ')*)#'
                all_text += text

            return all_text
        else:
            return "Can't find div"
    else:
        return "no response"

# 테스트 코드
if __name__ == "__main__":
    tor_connection1 = TorConnect()
    tor_connection2 = TorConnect()
    print("Singleton >", tor_connection1 is tor_connection2)  # True

    filename = 'Ahmia_url.csv'
    df = pd.read_csv(filename)
    urls = df.iloc[:, 1]

    i=0
    for url in urls:
        print(f"{i}'st now")
        text = find_text(url, tor_connection1)
        print(text)
        df.at[i, 'main_text'] = text
        i += 1

   
    df.to_csv(f'{filename}_text.csv', encoding='utf-8')

    response = tor_connection1.Get("https://httpbin.org/ip")
    print("Your IP address (through Tor):", response.json()["origin"])
