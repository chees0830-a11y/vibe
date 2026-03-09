import json
from bs4 import BeautifulSoup

def analyze_html():
    with open('c:/Users/kt cloud/Desktop/electricity/temp_kepco_html.txt', 'r', encoding='utf-8') as f:
        html = f.read()

    soup = BeautifulSoup(html, 'html.parser')
    
    keywords = [
        '청구년월', '당월 청구 요금', '당월요금계', '청구금액', 
        '기본요금', '전력량요금', '기후환경요금', '연료비조정액', 
        '부가가치세', '전력기반기금', '당월사용량', '경부하', '중간부하', '최대부하'
    ]

    results = {}
    for kw in keywords:
        elements = soup.find_all(string=lambda text: text and kw in text)
        kw_info = []
        for el in elements:
            parent = el.parent
            info = {
                'tag': parent.name,
                'class': parent.get('class'),
                'id': parent.get('id'),
                'text': parent.text.strip(),
            }
            if parent.parent:
                info['parent_tag'] = parent.parent.name
                info['parent_class'] = parent.parent.get('class')
                info['parent_id'] = parent.parent.get('id')
                info['parent_text'] = parent.parent.text.strip()[:200]
            kw_info.append(info)
        results[kw] = kw_info

    with open('c:/Users/kt cloud/Desktop/electricity/html_analysis.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
        
if __name__ == '__main__':
    analyze_html()
