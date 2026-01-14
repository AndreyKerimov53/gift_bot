import re

def find_nft_links(text):
    """Ищет NFT ссылки в тексте"""
    pattern = r'https://t\.me/nft/[A-Za-z0-9_-]+-\d+'
    return re.findall(pattern, text)
def parse_nft_info(url):
    """Извлекает информацию из NFT ссылки"""
    # Пример: https://t.me/nft/SakuraFlower-79027
    parts = url.split('/')
    if len(parts) >= 5:
        collection_nft = parts[-1]  # SakuraFlower-79027
        collection, nft_id = collection_nft.split('-')
        return {
            'collection': collection,
            'nft_id': nft_id,
            'full_url': url
        }
    return None
