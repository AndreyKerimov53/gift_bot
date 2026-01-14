from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, BotCommand, BotCommandScopeAllGroupChats
import asyncio
import os
import traceback
from dotenv import load_dotenv
from nft_parser import find_nft_links
from database import add_nft, get_chat_members_from_db, save_chat_member, add_nft_owner, get_nft_owners, add_nft_owner_safe, clear_nft_by_collection
from nft_scanner import scan_nft_range
import re
from rapidfuzz import fuzz
load_dotenv()

bot = Bot(token=os.getenv("BOT_TOKEN"))
dp = Dispatcher()


async def get_current_chat_members(chat_id):
    """Простая рабочая версия - только администраторы (С ДЕБАГОМ)"""
    print(f"🔍 НАЧАЛО get_current_chat_members для chat_id: {chat_id}")
    print(f"📱 Тип chat_id: {type(chat_id)}, значение: {chat_id}")
    
    try:
        from database import clear_old_chat_members, save_chat_member
        
        print(f"🧹 Очищаю базу участников...")
        deleted = clear_old_chat_members(chat_id)
        print(f"✅ Удалено {deleted} старых записей")
        
        current_members = []
        
        # ТОЛЬКО этот метод работает в вашей версии aiogram
        print(f"📡 Получаю администраторов через get_chat_administrators...")
        
        try:
            admins = await bot.get_chat_administrators(chat_id)
            print(f"✅ Получено {len(admins)} администраторов")
            
            for i, admin in enumerate(admins, 1):
                user = admin.user
                print(f"👑 Админ #{i}:")
                print(f"   • ID: {user.id}")
                print(f"   • Имя: '{user.first_name}'")
                print(f"   • Username: @{user.username}")
                print(f"   • Бот: {user.is_bot}")
                print(f"   • Статус: {admin.status}")
                
                if user.is_bot:
                    print(f"🤖 Пропускаю бота: {user.id}")
                    continue
                    
                print(f"💾 Сохраняю в базу...")
                
                save_chat_member(
                    chat_id=chat_id,
                    user_id=user.id,
                    username=user.username,
                    first_name=user.first_name,
                    last_name=user.last_name
                )
                
                current_members.append({
                    'user_id': str(user.id),
                    'username': user.username,
                    'first_name': user.first_name or '',
                    'last_name': user.last_name or ''
                })
                
                print(f"✅ Сохранён админ #{len(current_members)}: {user.first_name}")
            
            print(f"🎯 ИТОГО сохранено администраторов: {len(current_members)}")
            
            # Дополнительная информация
            if current_members:
                print(f"📋 СПИСОК сохраненных администраторов:")
                for j, member in enumerate(current_members, 1):
                    print(f"   {j}. {member['first_name']} (@{member['username']}) ID: {member['user_id']}")
            else:
                print(f"📭 Не сохранено ни одного администратора!")
                
            # Проверяем общее количество участников для сравнения
            try:
                total_count = await bot.get_chat_member_count(chat_id)
                print(f"📊 Всего участников в чате: {total_count}")
                print(f"📈 Администраторов: {len(current_members)} из {total_count}")
                
                if len(current_members) < total_count - 1:  # -1 для бота
                    print(f"⚠️ ВНИМАНИЕ: Бот видит только администраторов!")
                    print(f"⚠️ Обычные участники не будут включены в проверку!")
                    
            except Exception as count_error:
                print(f"❌ Не могу получить общее количество участников: {count_error}")
            
        except Exception as e:
            print(f"❌ Ошибка получения администраторов: {e}")
            print(f"📋 Детали ошибки: {str(e)}")
            import traceback
            print("🔧 Трейсбек:")
            traceback.print_exc()
        
        print(f"🔚 КОНЕЦ get_current_chat_members")
        return current_members
        
    except Exception as e:
        print(f"💥 КРИТИЧЕСКАЯ ошибка в get_current_chat_members: {e}")
        import traceback
        print("🔥 Полный трейсбек:")
        traceback.print_exc()
        return []
    
# Состояния для FSM
class NFTStates(StatesGroup):
    waiting_for_gift_name = State()  # Ожидание названия подарка
    scanning_in_progress = State()   # Сканирование в процессе

@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    """Команда /start"""
    start_text = """
👋 <b>Привет, это @papnk_bot!</b>

I can help you manage and check NFT collections in Telegram groups. If you're new to NFT checking, please see the instructions.

You can control me by sending these commands:

<b>NFT Management</b>
/check - проверить NFT коллекцию
/clear - очистить базу данных NFT

<b>Bot Settings</b>
/help - помощь с багами и предложения о доработке
/start - показать это сообщение
"""
    
    await message.answer(start_text, parse_mode="HTML")

@dp.message(Command("check"))
async def cmd_check(message: types.Message, state: FSMContext):
    """Начинает проверку NFT"""
    # Проверяем, что это группа
    if message.chat.type not in ["group", "supergroup"]:
        await message.answer("❌ Эта команда работает только в группах!")
        return
    
    await message.answer(
        "🔍 **Проверка NFT подарков**\n\n"
        "Введите название коллекции подарков\n"
        "(например: SakuraFlower):"
    )
    await state.set_state(NFTStates.waiting_for_gift_name)


@dp.message(NFTStates.waiting_for_gift_name)
async def process_gift_name(message: types.Message, state: FSMContext):
    """Обрабатывает введённое название подарка"""
    gift_name = message.text.strip()
    
    if not gift_name or len(gift_name) < 2:
        await message.answer("❌ Название слишком короткое. Попробуйте снова:")
        return
    
    await message.answer(f"🔍 Сканирую NFT коллекцию: {gift_name}...\nЭто может занять несколько минут.")
    
    try:
        # Используем умное сканирование
        from nft_scanner import smart_scan_nft
        found_nfts = await smart_scan_nft(gift_name, max_limit=500000)
    
    except Exception as e:
        await message.answer(f"❌ Ошибка при сканировании: {e}")
        await state.clear()
        return
    
    if not found_nfts:
        await message.answer(f"❌ NFT коллекция '{gift_name}' не найдена.")
        await state.clear()
        return
    
    # Очищаем старые данные
    # Очищаем только данные ЭТОЙ коллекции (не всю БД)
    from database import clear_nft_by_collection
    deleted_count = clear_nft_by_collection(message.chat.id, gift_name)

    if deleted_count > 0:
        await message.answer(f"🧹 Очищено {deleted_count} старых записей коллекции {gift_name}")


    # Сохраняем владельцев в базу
    from database import add_nft_owner
    saved_count = 0
    
    # NEW: Подсчитываем уникальных владельцев
    unique_owners = set()
    
    for nft in found_nfts:
        if add_nft_owner_safe(message.chat.id, nft['url'], nft['owner']):
            saved_count += 1
            # Добавляем владельца в множество уникальных
            if nft.get('owner') and nft['owner'].get('name'):
                unique_owners.add(nft['owner']['name'])
    
    
    print("👥 Получаю текущий список участников чата...")
    try:
        chat_members = await get_current_chat_members(message.chat.id)
        print(f"✅ Получено {len(chat_members)} участников")
    except Exception as e:
        print(f"❌ Ошибка получения участников: {e}")
        # Запасной вариант - из базы
        from database import get_chat_members_from_db
        chat_members = get_chat_members_from_db(message.chat.id)
        print(f"📊 Участников в базе: {len(chat_members)}")
    chat_members = await get_current_chat_members(message.chat.id)

    # Получаем владельцев NFT
    from database import get_nft_owners
    nft_owners = get_nft_owners(message.chat.id)

    # В process_gift_name, после сохранения NFT:

    print(f"🔍 ДЕТАЛЬНЫЙ ДЕБАГ СОХРАНЕНИЯ NFT:")
    print(f"   • Chat ID: {message.chat.id}")
    print(f"   • Название коллекции: {gift_name}")
    print(f"   • Найдено NFT: {len(found_nfts)}")
    print(f"   • Уникальных имен владельцев: {len(unique_owners)}")

    # Показываем первых 10 найденных NFT
    print(f"📋 ПЕРВЫЕ 10 НАЙДЕННЫХ NFT:")
    for i, nft in enumerate(found_nfts[:10], 1):
        owner_name = nft.get('owner', {}).get('name', 'Без имени')
        print(f"   {i}. Владелец: {owner_name}, URL: {nft.get('url', 'Без URL')[:50]}...")

    # Показываем сохранение в базу
    print(f"💾 ПРОЦЕСС СОХРАНЕНИЯ В БАЗУ:")
    for i, nft in enumerate(found_nfts[:5], 1):
        owner_name = nft.get('owner', {}).get('name', 'Без имени')
        success = add_nft_owner_safe(message.chat.id, nft['url'], nft['owner'])
        print(f"   {i}. {owner_name}: {'✅ Успех' if success else '❌ Ошибка'}")

    # После получения из базы
    print(f"📊 ДАННЫЕ ИЗ БАЗЫ ПОСЛЕ СОХРАНЕНИЯ:")
    print(f"   • Chat ID для запроса: {message.chat.id}")
    print(f"   • Вызов get_nft_owners({message.chat.id})")

    # Получаем и показываем
    from database import get_nft_owners
    db_owners = get_nft_owners(message.chat.id)
    print(f"   • Получено из базы: {len(db_owners)} записей")

    if db_owners:
        print(f"📋 ПЕРВЫЕ 5 ИЗ БАЗЫ:")
        for i, owner in enumerate(db_owners[:5], 1):
            print(f"   {i}. Имя: {owner.get('name', 'Нет')}, ID: {owner.get('id', 'Нет')}")
    else:
        print(f"⚠️ БАЗА ПУСТАЯ! Проверьте:")
        print(f"   1. Функцию add_nft_owner_safe")
        print(f"   2. Подключение к БД")
        print(f"   3. Chat ID: {message.chat.id}")

    extra_members = []

    # Создаем список имен владельцев NFT (нижний регистр, без @)
    nft_names_lower = []
    for owner in nft_owners:
        name = owner.get('name', '').strip()
        if name:
            # Приводим к нижнему регистру, убираем @
            name = name.lower().strip().lstrip('@')
            nft_names_lower.append(name)

    print(f"📋 Уникальных имен NFT владельцев: {len(nft_names_lower)}")

    # Проверяем участников
    for member in chat_members:
        # Получаем имя участника
        member_name = member.get('first_name', '').strip()
        if not member_name:
            username = member.get('username', '').strip()
            if username:
                member_name = username.lstrip('@')
    
        if not member_name:
            continue
    
        # Приводим к нижнему регистру
        member_name_lower = member_name.lower().strip()
    
        # Проверяем
        if member_name_lower not in nft_names_lower:
            extra_members.append(member)
            print(f"🚫 Лишний: {member_name}")

    print(f"🎯 ИТОГО лишних: {len(extra_members)} из {len(chat_members)} участников")

    # Сохраняем данные для кнопок
    # MODIFIED: Добавили unique_owners в данные
    await state.update_data({
        'gift_name': gift_name,
        'found_nfts': len(found_nfts),
        'saved_count': saved_count,
        'unique_owners': len(unique_owners),  # NEW: Сохраняем количество уникальных владельцев
        'extra_members': extra_members,
        'nft_owners': nft_owners,
        'chat_members': chat_members
    })
    
    # MODIFIED: Добавили кнопку "🐋 Киты" в меню
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👥 Все владельцы", callback_data="show_owners"),
            InlineKeyboardButton(text="🚫 Лишние люди", callback_data="show_extra")
        ],
        [
            InlineKeyboardButton(text="🐋 Киты", callback_data="show_whales"),  # NEW: Кнопка "Киты"
            InlineKeyboardButton(text="📊 Статистика", callback_data="show_stats")
        ],
        [
            InlineKeyboardButton(text="❌ Закрыть", callback_data="close")
        ]
    ])
    total_in_chat = 0
    try:
        total_in_chat = await bot.get_chat_member_count(message.chat.id)
    except:
        pass

    response = f"""
    ✅ **Сканирование завершено!**

    📊 **Результаты NFT:**
    • Коллекция: {gift_name}
    • Найдено NFT: {len(found_nfts)}
    • Уникальных владельцев: {len(unique_owners)}
    • Сохранено владельцев: {saved_count}

    👥 **Информация о чате:**
    • Всего участников: {total_in_chat}
    • Администраторов: {len(chat_members)}
    • Владельцев NFT: {len(nft_owners)}
    • Лишних людей: {len(extra_members)}
    """

    if len(chat_members) < total_in_chat:
        response += f"""
    ⚠️ **Ограничение:**
    Бот видит только {len(chat_members)} администраторов из {total_in_chat} участников.
    Для полной проверки сравните список владельцев NFT с участниками вручную.
    """

    response += """
    **Выберите действие:**
    """
    
    await message.answer(response, reply_markup=keyboard)
    await state.set_state(NFTStates.scanning_in_progress)

# Функция для генерации страницы с владельцами
async def get_owners_page(owners, page=0, items_per_page=15):
    """Генерация страницы с владельцами"""
    print(f"\n=== DEBUG get_owners_page ===")
    print(f"Всего владельцев: {len(owners)}, запрошена страница: {page}")
    
    if not owners:
        print("Нет владельцев")
        return "❌ Владельцы NFT не найдены", None
    
    # Вычисляем total_pages
    total_pages = max(1, (len(owners) + items_per_page - 1) // items_per_page)
    print(f"items_per_page: {items_per_page}, total_pages: {total_pages}")
    
    # Проверяем что запрашиваемая страница существует
    if page < 0:
        page = 0
    elif page >= total_pages:
        page = total_pages - 1
    
    start_idx = page * items_per_page
    end_idx = min(start_idx + items_per_page, len(owners))
    
    print(f"Диапазон индексов: [{start_idx}:{end_idx}] из {len(owners)}")
    
    response = f"👥 Все владельцы NFT ({page + 1}/{total_pages}) - всего {len(owners)}:\n\n"
    
    # Счетчик пустых строк
    empty_lines = 0
    items_shown = 0
    stopped_early = False
    
    for i in range(start_idx, end_idx):
        owner = owners[i]
        
        # Проверяем на пустые строки
        if not owner['name'].strip() and not owner.get('id'):
            empty_lines += 1
            if empty_lines >= 5:
                response += f"\n⚠️ Достигнут конец коллекции (5 пустых строк)"
                stopped_early = True
                break
        else:
            empty_lines = 0
            
        # Формируем строку
        line = f"{i + 1}. {owner['name']}"
        if owner.get('id'):
            line += f" (ID: {owner['id']})"
        line += "\n"
        response += line
        items_shown += 1
    
    print(f"Показано элементов: {items_shown}, остановлено рано: {stopped_early}")
    print(f"end_idx ({end_idx}) < len(owners) ({len(owners)})? {end_idx < len(owners)}")
    
    # Создаем клавиатуру пагинации
    buttons = []
    
    # Кнопка "Назад" если не первая страница
    if page > 0:
        buttons.append(InlineKeyboardButton(text="◀ Назад", callback_data=f"owners_prev_{page}"))
        print(f"Добавлена кнопка Назад для страницы {page}")
    
    # Номер страницы
    page_text = f"{page + 1}/{total_pages}"
    buttons.append(InlineKeyboardButton(text=page_text, callback_data="page_info"))
    
    # Кнопка "Вперед" если есть следующая страница и не остановились из-за пустых строк
    has_more_items = end_idx < len(owners)
    can_continue = not stopped_early
    
    if has_more_items and can_continue:
        next_data = f"owners_next_{page}"
        buttons.append(InlineKeyboardButton(text="Вперед ▶", callback_data=next_data))
        print(f"Добавлена кнопка Вперед: {next_data}")
    else:
        print(f"Нет кнопки Вперед: has_more_items={has_more_items}, can_continue={can_continue}")
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        buttons,
        [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
    ])
    
    print(f"Итоговые кнопки: {[btn.text for btn in buttons]}")
    print(f"=== КОНЕЦ DEBUG ===\n")
    return response, keyboard

# NEW: Функция для генерации страницы с китами (владельцы с несколькими NFT)
async def get_whales_page(owners, page=0, items_per_page=15):
    """Генерация страницы с китами (владельцы с несколькими NFT)"""
    if not owners:
        return "❌ Владельцы NFT не найдены", None
    
    # Считаем сколько NFT у каждого владельца
    owner_counts = {}
    for owner in owners:
        owner_name = owner['name']
        if owner_name in owner_counts:
            owner_counts[owner_name] += 1
        else:
            owner_counts[owner_name] = 1
    
    # Фильтруем только китов (у кого 2+ NFT)
    whales = owner_counts
    
    if not whales:
        return "❌ Владельцы NFT не найдены", None
    
    # Сортируем по количеству NFT (по убыванию)
    sorted_whales = sorted(whales.items(), key=lambda x: x[1], reverse=True)
    
    total_pages = max(1, (len(sorted_whales) + items_per_page - 1) // items_per_page)
    
    # Проверяем что запрашиваемая страница существует
    if page < 0:
        page = 0
    elif page >= total_pages:
        page = total_pages - 1
    
    start_idx = page * items_per_page
    end_idx = min(start_idx + items_per_page, len(sorted_whales))
    
    response = f"🐋 Киты ({page + 1}/{total_pages}) - всего {len(sorted_whales)}:\n\n"
    
    for i in range(start_idx, end_idx):
        owner_name, count = sorted_whales[i]
        response += f"{i + 1}. {owner_name} {count} NFT\n"
    
    # Создаем клавиатуру пагинации
    buttons = []
    
    # Кнопка "Назад" если не первая страница
    if page > 0:
        buttons.append(InlineKeyboardButton(text="◀ Назад", callback_data=f"whales_prev_{page}"))
    
    # Номер страницы
    page_text = f"{page + 1}/{total_pages}"
    buttons.append(InlineKeyboardButton(text=page_text, callback_data="page_info"))
    
    # Кнопка "Вперед" если есть следующая страница
    if end_idx < len(sorted_whales):
        buttons.append(InlineKeyboardButton(text="Вперед ▶", callback_data=f"whales_next_{page}"))
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        buttons,
        [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
    ])
    
    return response, keyboard

# Функция для генерации страницы с лишними людьми
async def get_extra_page(extra, page=0, items_per_page=15):
    """Генерация страницы с лишними людьми"""
    if not extra:
        return "✅ Отлично! Все участники чата имеют NFT!", None
    
    total_pages = max(1, (len(extra) + items_per_page - 1) // items_per_page)
    
    # Проверяем что запрашиваемая страница существует
    if page < 0:
        page = 0
    elif page >= total_pages:
        page = total_pages - 1
    
    start_idx = page * items_per_page
    end_idx = min(start_idx + items_per_page, len(extra))
    
    response = f"🚫 Участники без NFT ({page + 1}/{total_pages}) - всего {len(extra)}:\n\n"
    
    empty_lines = 0
    items_shown = 0
    stopped_early = False
    
    for i in range(start_idx, end_idx):
        member = extra[i]
        name = member.get('first_name', '')
        if member.get('last_name'):
            name += f" {member['last_name']}"
        name = name.strip() or member.get('username', f"ID: {member['user_id']}")
        
        # Проверяем на пустые строки
        if not name.strip() and not member.get('username'):
            empty_lines += 1
            if empty_lines >= 5:
                response += f"\n⚠️ Достигнут конец списка (5 пустых строк)"
                stopped_early = True
                break
        else:
            empty_lines = 0
            
        line = f"{i + 1}. {name}"
        if member.get('username'):
            line += f" (@{member['username']})"
        line += "\n"
        response += line
        items_shown += 1
    
    # Создаем клавиатуру пагинации
    buttons = []
    
    # Кнопка "Назад" если не первая страница
    if page > 0:
        buttons.append(InlineKeyboardButton(text="◀ Назад", callback_data=f"extra_prev_{page}"))
    
    # Номер страницы
    page_text = f"{page + 1}/{total_pages}"
    buttons.append(InlineKeyboardButton(text=page_text, callback_data="page_info"))
    
    # Кнопка "Вперед" если есть следующая страница и не остановились из-за пустых строк
    if end_idx < len(extra) and not stopped_early:
        buttons.append(InlineKeyboardButton(text="Вперед ▶", callback_data=f"extra_next_{page}"))
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        buttons,
        [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
    ])
    
    return response, keyboard

# ← ОБЩИЙ ОБРАБОТЧИК ВСЕХ КНОПОК (ТОЛЬКО ОДИН!)
@dp.callback_query()
async def handle_all_callbacks(callback: types.CallbackQuery, state: FSMContext):
    """Обрабатывает ВСЕ нажатия кнопок"""
    print(f"\n=== DEBUG handle_all_callbacks ===")
    print(f"Нажата кнопка: {callback.data}")
    current_state = await state.get_state()
    print(f"Текущее состояние: {current_state}")
    
    # Получаем данные из состояния
    data = await state.get_data()
    
    # 1. Обработка кнопок пагинации владельцев (работает всегда)
    if callback.data.startswith('owners_prev_') or callback.data.startswith('owners_next_'):
        print(f"Это кнопка пагинации владельцев")
        
        try:
            owners = data.get('nft_owners', [])
            print(f"Всего владельцев: {len(owners)}")
            
            if not owners:
                await callback.answer("Нет данных")
                return
            
            # Разбираем callback_data
            parts = callback.data.split('_')
            action = parts[1]  # 'prev' или 'next'
            current_page = int(parts[2])  # Текущая страница из callback_data
            
            # Вычисляем новую страницу
            new_page = current_page - 1 if action == 'prev' else current_page + 1
            print(f"Действие: {action}, старая страница: {current_page}, новая: {new_page}")
            
            # Получаем страницу
            response, keyboard = await get_owners_page(owners, new_page)
            
            if response and keyboard:
                await callback.message.edit_text(response, reply_markup=keyboard)
                await state.update_data({'current_owner_page': new_page})
                await callback.answer()
            else:
                await callback.answer("Нет такой страницы")
                
        except Exception as e:
            print(f"Ошибка в пагинации владельцев: {e}")
            import traceback
            traceback.print_exc()
            await callback.answer("Ошибка переключения")
    
    # NEW: Обработка кнопок пагинации китов
    elif callback.data.startswith('whales_prev_') or callback.data.startswith('whales_next_'):
        print(f"Это кнопка пагинации китов")
        
        try:
            owners = data.get('nft_owners', [])
            
            if not owners:
                await callback.answer("Нет данных")
                return
            
            # Разбираем callback_data
            parts = callback.data.split('_')
            action = parts[1]  # 'prev' или 'next'
            current_page = int(parts[2])  # Текущая страница из callback_data
            
            # Вычисляем новую страницу
            new_page = current_page - 1 if action == 'prev' else current_page + 1
            
            # Получаем страницу
            response, keyboard = await get_whales_page(owners, new_page)
            
            if response and keyboard:
                await callback.message.edit_text(response, reply_markup=keyboard)
                await state.update_data({'current_whales_page': new_page})
                await callback.answer()
            else:
                await callback.answer("Нет такой страницы")
                
        except Exception as e:
            print(f"Ошибка в пагинации китов: {e}")
            await callback.answer("Ошибка переключения")
    
    # 2. Обработка кнопок пагинации лишних людей (работает всегда)
    elif callback.data.startswith('extra_prev_') or callback.data.startswith('extra_next_'):
        print(f"Это кнопка пагинации лишних людей")
        
        try:
            extra = data.get('extra_members', [])
            
            if not extra:
                await callback.answer("Нет данных")
                return
            
            # Разбираем callback_data
            parts = callback.data.split('_')
            action = parts[1]  # 'prev' или 'next'
            current_page = int(parts[2])  # Текущая страница из callback_data
            
            # Вычисляем новую страницу
            new_page = current_page - 1 if action == 'prev' else current_page + 1
            
            # Получаем страницу
            response, keyboard = await get_extra_page(extra, new_page)
            
            if response and keyboard:
                await callback.message.edit_text(response, reply_markup=keyboard)
                await state.update_data({'current_extra_page': new_page})
                await callback.answer()
            else:
                await callback.answer("Нет такой страницы")
                
        except Exception as e:
            print(f"Ошибка в пагинации лишних: {e}")
            await callback.answer("Ошибка переключения")
    
    # 3. Обработка основных кнопок меню (только в состоянии scanning_in_progress)
    elif current_state == "NFTStates:scanning_in_progress":
        print(f"Это основная кнопка меню (в правильном состоянии)")
        
        if callback.data == "show_owners":
            # Получаем всех владельцев
            owners = data.get('nft_owners', [])
            
            print(f"Всего владельцев в данных: {len(owners)}")
            
            if not owners:
                response = "❌ Владельцы NFT не найдены"
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
                ])
            else:
                # Показываем первую страницу
                page = 0
                print(f"Показываю первую страницу ({page})")
                
                response, keyboard = await get_owners_page(owners, page)
                
                # Сохраняем текущую страницу
                await state.update_data({'current_owner_page': page})
            
            await callback.message.edit_text(response, reply_markup=keyboard)
            await callback.answer()
        
        elif callback.data == "show_extra":
            # Получаем лишних людей
            extra = data.get('extra_members', [])
            
            if not extra:
                response = "✅ **Отлично!** Все участники чата имеют NFT!"
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
                ])
            else:
                # Показываем первую страницу
                page = 0
                response, keyboard = await get_extra_page(extra, page)
                
                # Сохраняем текущую страницу
                await state.update_data({'current_extra_page': page})
            
            await callback.message.edit_text(response, reply_markup=keyboard)
            await callback.answer()
        
        # NEW: Обработка кнопки "Киты"
        elif callback.data == "show_whales":
            # Получаем всех владельцев
            owners = data.get('nft_owners', [])
            
            if not owners:
                response = "❌ Владельцы NFT не найдены"
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
                ])
            else:
                # Показываем первую страницу китов
                page = 0
                response, keyboard = await get_whales_page(owners, page)
                
                # Сохраняем текущую страницу
                await state.update_data({'current_whales_page': page})
            
            await callback.message.edit_text(response, reply_markup=keyboard)
            await callback.answer()
        
        elif callback.data == "show_stats":
            # Показываем статистику
            found_nfts = data.get('found_nfts', 0)
            saved_count = data.get('saved_count', 0)
            unique_owners = data.get('unique_owners', saved_count)  # MODIFIED: Берем уникальных владельцев
            chat_members = data.get('chat_members', [])
            nft_owners = data.get('nft_owners', [])
            extra = data.get('extra_members', [])
            
            # MODIFIED: Обновили статистику с уникальными владельцами
            response = f"""
            📊 **Детальная статистика:**
            
            • Коллекция: {data.get('gift_name', 'Неизвестно')}
            • Найдено NFT: {found_nfts}
            • Уникальных владельцев: {unique_owners}  # MODIFIED
            • Сохранено в БД: {saved_count}
            
            • Всего участников: {len(chat_members)}
            • Владельцев NFT: {len(nft_owners)}
            • Без NFT: {len(extra)}
            
            • Среднее NFT на владельца: {round(found_nfts / max(unique_owners, 1), 2)}  # NEW
            • Процент охвата: {round((len(nft_owners) / max(len(chat_members), 1)) * 100, 1)}%
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад к меню", callback_data="back_to_menu")]
            ])
            await callback.message.edit_text(response, reply_markup=keyboard)
            await callback.answer()
        
        elif callback.data == "close":
            await callback.message.delete()
            await callback.answer("Закрыто")
            await state.clear()
            return
        
        elif callback.data == "back_to_menu":
            # MODIFIED: Обновили меню с кнопкой "Киты" и уникальными владельцами
            response = f"""
            ✅ **Сканирование завершено!**
            
            📊 **Результаты:**
            • Коллекция: {data.get('gift_name', '')}
            • Найдено NFT: {data.get('found_nfts', 0)}
            • Сохранено владельцев: {data.get('saved_count', 0)}
            • Уникальных владельцев: {data.get('unique_owners', data.get('saved_count', 0))} 
            • Участников чата: {len(data.get('chat_members', []))}
            • Владельцев NFT: {len(data.get('nft_owners', []))}
            • Лишних людей: {len(data.get('extra_members', []))}
            
            **Выберите действие:**
            """
            
            # MODIFIED: Добавили кнопку "Киты" в меню
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="👥 Все владельцы", callback_data="show_owners"),
                    InlineKeyboardButton(text="🚫 Лишние люди", callback_data="show_extra")
                ],
                [
                    InlineKeyboardButton(text="🐋 Киты", callback_data="show_whales"),  # NEW: Кнопка "Киты"
                    InlineKeyboardButton(text="📊 Статистика", callback_data="show_stats")
                ],
                [
                    InlineKeyboardButton(text="❌ Закрыть", callback_data="close")
                ]
            ])
            
            await callback.message.edit_text(response, reply_markup=keyboard)
            await state.set_state(NFTStates.scanning_in_progress)
            await callback.answer()
        
        else:
            await callback.answer("Неизвестная команда")
    
    else:
        print(f"Кнопка нажата вне состояния scanning_in_progress: {callback.data}")
        await callback.answer("Действие недоступно")

# ← КОНЕЦ ОБРАБОТЧИКА КНОПОК
# НИКАКИХ ДРУГИХ @dp.callback_query() ЗДЕСЬ НЕ ДОЛЖНО БЫТЬ!


# ← ВСТАВЬТЕ ЗДЕСЬ, ПОСЛЕ cmd_stats И ПЕРЕД cmd_help
@dp.message(Command("clear"))
async def cmd_clear(message: types.Message):
    """Очищает все данные NFT для этого чата"""
    from database import clear_nft_owners
    
    if clear_nft_owners(message.chat.id):
        await message.answer("✅ База данных очищена для этого чата.")
    else:
        await message.answer("❌ Ошибка при очистке базы данных.")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Нужна помощь или нашли ошибку?"""
    help_text = """🆘 <b>По всем вопросам писать → @papnk</b>"""
    
    await message.answer(help_text, parse_mode="HTML")

@dp.message(Command("debug_chat"))
async def cmd_debug_chat(message: types.Message):
    """Детальная отладка чата"""
    chat_id = message.chat.id
    
    response = f"""
🔍 **ДЕТАЛЬНАЯ ОТЛАДКА ЧАТА**

📋 **Информация о чате:**
• ID: {chat_id}
• Название: {message.chat.title}
• Тип: {message.chat.type}
• Username: @{message.chat.username}

👤 **Информация о пользователе:**
• Ваш ID: {message.from_user.id}
• Ваше имя: {message.from_user.first_name}
• Ваш username: @{message.from_user.username}

🤖 **Информация о боте:**
• ID бота: {bot.id}
• Username бота: @{(await bot.me()).username}
"""
    
    await message.answer(response)
    
    # Пробуем получить статус бота
    try:
        bot_member = await bot.get_chat_member(chat_id, bot.id)
        await message.answer(
            f"📊 **Статус бота в этом чате:**\n"
            f"• Статус: {bot_member.status}\n"
            f"• Администратор: {'✅ ДА' if bot_member.status in ['administrator', 'creator'] else '❌ НЕТ'}\n"
            f"• Может управлять чатом: {bot_member.can_manage_chat if hasattr(bot_member, 'can_manage_chat') else 'Неизвестно'}"
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка получения статуса бота: {e}")


@dp.message(Command("test_methods"))
async def cmd_test_methods(message: types.Message):
    """Тестирует доступные методы"""
    try:
        chat_id = message.chat.id
        
        # Проверяем какие методы доступны у bot
        methods = [m for m in dir(bot) if 'chat' in m.lower() and 'member' in m.lower()]
        
        response = f"""
🔍 **Доступные методы у bot:** 
{chr(10).join(f'• {m}' for m in sorted(methods))}
"""
        
        await message.answer(response)
        
        # Тестируем каждый метод
        for method_name in ['get_chat_members', 'get_chat_member_count', 'get_chat_administrators']:
            if hasattr(bot, method_name):
                try:
                    result = await getattr(bot, method_name)(chat_id)
                    if isinstance(result, list):
                        await message.answer(f"✅ {method_name}: вернул {len(result)} элементов")
                    else:
                        await message.answer(f"✅ {method_name}: {result}")
                except Exception as e:
                    await message.answer(f"❌ {method_name}: {str(e)[:100]}")
                    
    except Exception as e:
        await message.answer(f"💥 Ошибка: {e}")

@dp.message(lambda message: message.new_chat_members)
async def new_chat_members(message: types.Message):
    """Сохраняет новых участников чата"""
    for member in message.new_chat_members:
        save_chat_member(
            chat_id=message.chat.id,
            user_id=member.id,
            username=member.username,
            first_name=member.first_name,
            last_name=member.last_name
        )

@dp.message()
async def handle_message(message: types.Message):
    """Обработка всех сообщений с NFT ссылками"""
    nft_links = find_nft_links(message.text or "")
    
    if nft_links:
        for link in nft_links:
            # Сохраняем в базу
            success = add_nft(
                chat_id=message.chat.id,
                sender_id=message.from_user.id,
                sender_name=message.from_user.first_name,
                nft_url=link
            )
        
        await message.reply(f"🎁 Найдено NFT: {len(nft_links)} (сохранено в базу)")

async def set_bot_commands():
    """Устанавливает меню команд бота ТОЛЬКО для групп"""
    commands = [
        BotCommand(command="check", description="🔍 Проверить NFT коллекцию"),
        BotCommand(command="clear", description="🧹 Очистить базу данных"),
        BotCommand(command="help", description="🆘 Помощь и поддержка"),
        BotCommand(command="start", description="👋 Начать работу с ботом"),
    ]
    
    # Устанавливаем команды ТОЛЬКО для групп
    await bot.set_my_commands(
        commands, 
        scope=BotCommandScopeAllGroupChats()  # ← Ключевой параметр!
    )
    print("✅ Меню команд установлено для групп")
async def main():
    """Основная функция"""
    print("🚀 Запускаем NFT бота с пагинацией...")

    await set_bot_commands()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⏹ Бот остановлен")
    except Exception as e:
        print(f"❌ Ошибка: {e}")