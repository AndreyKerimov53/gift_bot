import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re

# ▼▼▼ ЗАМЕНИ ЭТУ ФУНКЦИЮ ▼▼▼
def parse_owner_name_universal(html):
    """Универсальный парсер - TON адреса и Telegram usernames"""
    try:
        soup = BeautifulSoup(html, 'lxml')
        text = str(soup)
        
        # 1. В классе tgme_gift_owner_address (Telegram NFT)
        owner_span = soup.find('span', class_='tgme_gift_owner_address')
        if owner_span and owner_span.text:
            owner = owner_span.text.strip()
            if owner:
                return owner
        
        # 2. В таблице с Owner/Владелец
        tables = soup.find_all('table')
        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                th = row.find('th')
                td = row.find('td')
                if th and td:
                    header = th.text.strip().lower()
                    if header in ['владелец', 'owner']:
                        value = td.text.strip()
                        if value:
                            if '<' in value:
                                value = re.sub(r'<[^>]+>', '', value)
                            return value
        
        # 3. TON адреса
        ton_matches = re.findall(r'(EQB|UQC|EQD|0:)[A-Za-z0-9+/_-]{48,}', text)
        for addr in ton_matches:
            idx = text.find(addr)
            context = text[max(0, idx-100):min(len(text), idx+100)].lower()
            if 'owner' in context or 'владелец' in context:
                return addr
        
        # 4. Telegram usernames (@username)
        username_matches = re.findall(r'@([A-Za-z0-9_]{5,32})', text)
        for username in username_matches:
            idx = text.find(f"@{username}")
            context = text[max(0, idx-100):min(len(text), idx+100)].lower()
            if ('owner' in context or 'владелец' in context or
                'user' in context or 'пользователь' in context):
                return f"@{username}"
        
        # 5. По структуре (div, span рядом с меткой)
        labels = soup.find_all(['div', 'span', 'p', 'th', 'td'], 
                               text=re.compile(r'^(Владелец|Owner|User|Пользователь)$', re.I))
        
        for label in labels:
            next_elem = label.find_next(['div', 'span', 'p', 'td'])
            if next_elem and next_elem.text.strip():
                value = next_elem.text.strip()
                if value:
                    return value
        
        # 6. Длинные строки (возможно TON без префикса)
        long_strings = re.findall(r'[A-Za-z0-9+/_-]{48,}', text)
        for string in long_strings:
            idx = text.find(string)
            context = text[max(0, idx-50):min(len(text), idx+50)].lower()
            if 'owner' in context or 'владелец' in context:
                return string
        
        return None
        
    except Exception as e:
        print(f"Ошибка парсера: {e}")
        return None
# ▲▲▲ КОНЕЦ ЗАМЕНЫ ▲▲▲

def parse_owner_name(html):
    """Главный парсер"""
    owner = parse_owner_name_universal(html)
    
    if owner:
        owner = owner.strip()
        if '<' in owner:
            owner = re.sub(r'<[^>]+>', '', owner)
        return owner
    
    return None

async def scan_nft_range_until_not_found(base_name, start_id=1, max_limit=1000):
    """Сканирует NFT пока они существуют"""
    found_nfts = []
    
    async with aiohttp.ClientSession() as session:
        nft_id = start_id
        consecutive_errors = 0
        max_errors = 5
        
        while nft_id <= max_limit and consecutive_errors < max_errors:
            url = f"https://t.me/nft/{base_name}-{nft_id}"
            
            try:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        html = await response.text()
                        
                        # УБРАЛИ ПРОВЕРКУ НА ДЕФОЛТНУЮ СТРАНИЦУ!
                        # Теперь парсим ВСЕ страницы со статусом 200
                        
                        owner_name = parse_owner_name(html)
                        
                        if owner_name:
                            owner_info = {
                                'name': owner_name.strip(),
                                'id': str(nft_id)
                            }
                            
                            found_nfts.append({
                                'url': url,
                                'id': nft_id,
                                'owner': owner_info,
                                'exists': True
                            })
                            
                            print(f"✅ {base_name}-{nft_id}: {owner_name[:30]}...")
                            consecutive_errors = 0
                        else:
                            print(f"⚠️  {base_name}-{nft_id}: владелец не найден")
                            consecutive_errors += 1
                        
                    elif response.status == 404:
                        print(f"❌ {base_name}-{nft_id}: не найден (404)")
                        consecutive_errors += 1
                        
                    else:
                        print(f"⚠️  {base_name}-{nft_id}: статус {response.status}")
                        consecutive_errors += 1
                        
            except asyncio.TimeoutError:
                print(f"⏰ {base_name}-{nft_id}: таймаут")
                consecutive_errors += 1
            except Exception as e:
                print(f"⚠️  {base_name}-{nft_id}: ошибка {e}")
                consecutive_errors += 1
            
            nft_id += 1
            await asyncio.sleep(0.1)
    
    return found_nfts

async def smart_scan_nft(base_name, max_limit=500000):
    """Умное сканирование NFT - БЕЗ ОГРАНИЧЕНИЯ 30"""
    print(f"🔍 Сканирую {base_name} до лимита {max_limit}...")
    # Только первые 30 для теста
    test_limit = min(30, max_limit)
    results = await scan_nft_range_until_not_found(base_name, 1, max_limit)
    
    print(f"📊 Найдено NFT: {len(results)}")
    
    # Просто возвращаем результаты
    return results

async def scan_nft_range(base_name, start_id=1, end_id=100):
    return await scan_nft_range_until_not_found(base_name, start_id, end_id)

async def test_scanner():
    print("🔍 Тестирую сканер...")
    results = await smart_scan_nft("heartlocket", max_limit=100)
    print(f"\n📊 Найдено NFT: {len(results)}")
    
    if results:
        print("\n🎯 Примеры:")
        for nft in results[:3]:
            print(f"  • {nft['url']}")
            print(f"    👤 Владелец: {nft['owner']['name'][:50]}...")
    
    return results

if __name__ == "__main__":
    asyncio.run(test_scanner())