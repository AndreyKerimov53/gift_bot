import asyncio
import aiohttp
from bs4 import BeautifulSoup
import re

async def analyze_heartlocket():
    '''Анализирует страницу heartlocket'''
    url = 'https://t.me/nft/heartlocket-1'
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            html = await response.text()
            
            soup = BeautifulSoup(html, 'lxml')
            
            print('🔍 Ищем владельца...')
            
            # 1. Ищем таблицу
            tables = soup.find_all('table')
            print(f'   Таблиц найдено: {len(tables)}')
            
            for i, table in enumerate(tables):
                print(f'\n   Таблица {i+1}:')
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        label = cells[0].text.strip()
                        value = cells[1].text.strip()
                        print(f'     {label}: {value}')
            
            # 2. Ищем "Владелец" в тексте
            print('\n🔍 Ищем "Владелец" в тексте...')
            if 'Владелец' in html:
                print('   ✅ "Владелец" найдено')
                # Покажем контекст
                import re
                matches = re.findall(r'Владелец[^<]*<[^>]*>([^<]+)', html)
                for match in matches[:3]:
                    print(f'     Контекст: {match[:50]}...')
            
            # 3. Сохраняем HTML для анализа
            with open('heartlocket_debug.html', 'w', encoding='utf-8') as f:
                f.write(html)
            print('\n💾 HTML сохранён в heartlocket_debug.html')

asyncio.run(analyze_heartlocket())