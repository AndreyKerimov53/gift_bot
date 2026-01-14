import asyncio
import aiohttp
from nft_scanner import parse_owner_name

async def test_heartlocket():
    '''Тестирует парсинг heartlocket'''
    url = 'https://t.me/nft/heartlocket-1'
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=10) as response:
            if response.status == 200:
                html = await response.text()
                
                print(f'Статус: {response.status}')
                print(f'Длина HTML: {len(html)}')
                
                # Проверяем дефолтную страницу
                if 'This NFT was created from a gift' in html:
                    print('⚠️  Дефолтная страница!')
                else:
                    print('✅ Не дефолтная страница')
                
                # Парсим
                owner = parse_owner_name(html)
                print(f'Найден владелец: {owner}')
                
                # Ищем "Владелец" вручную
                import re
                if 'Владелец' in html:
                    print('✅ "Владелец" найдено в тексте')
                    # Покажем контекст
                    match = re.search(r'Владелец[^<]*<[^>]*>([^<]+)', html)
                    if match:
                        print(f'   Контекст: {match.group(0)[:100]}...')
                
                return html
            else:
                print(f'❌ Статус: {response.status}')
                return None

asyncio.run(test_heartlocket())