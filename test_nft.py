import asyncio
import aiohttp

async def test_nft_exists():
    '''Проверяет существует ли NFT'''
    collections = ['SakuraFlower', 'heartlocket', 'StarNight', 'CryptoPunk']
    
    async with aiohttp.ClientSession() as session:
        for collection in collections:
            url = f'https://t.me/nft/{collection}-1'
            try:
                async with session.head(url, timeout=5) as response:
                    if response.status == 200:
                        print(f'✅ {collection}: СУЩЕСТВУЕТ (статус {response.status})')
                    else:
                        print(f'❌ {collection}: НЕ СУЩЕСТВУЕТ (статус {response.status})')
            except Exception as e:
                print(f'⚠️  {collection}: Ошибка {e}')

asyncio.run(test_nft_exists())