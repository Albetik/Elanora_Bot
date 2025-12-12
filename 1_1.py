import logging
import datetime
import random
import os
import asyncio
import uuid
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, CallbackQueryHandler, ContextTypes

# === Логирование ===
logging.basicConfig(
    filename='logs.txt',
    filemode='a',
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# === Файлы ===
DATA_FILE = 'user_data.txt'
REF_FILE = 'ref.txt'
PROMO_FILE = 'promo.txt'
GAME_FILE = 'game.txt'

# === Глобальные данные ===
user_data = {}
tic_tac_toe_games = {}
pending_invites = {}

# === Награды за уровни ===
LEVEL_REWARDS = {
    2: 10000,
    3: 15000,
    4: 20000,
    5: 30000,
    6: 50000
}
DEFAULT_HIGHER_LEVEL_REWARD = 70000

def get_level_reward(level):
    return LEVEL_REWARDS.get(level, DEFAULT_HIGHER_LEVEL_REWARD)

def xp_for_next_level(level):
    base_values = {
        1: 5000,
        2: 12000,
        3: 20000,
        4: 30000,
        5: 50000,
        6: 100000,
        7: 200000
    }
    if level in base_values:
        return base_values[level]
    else:
        return 200000 + (level - 7) * 100000

def get_max_bet_by_level(level):
    if level <= 6:
        limits = {
            1: 10000,
            2: 20000,
            3: 30000,
            4: 50000,
            5: 100000,
            6: 500000
        }
        return limits[level]
    else:
        return (level - 6) * 1000000

def load_user_data():
    ud = {}
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split(',')
                if len(parts) == 10:
                    (user_id, last_bonus, stones, username, referral_count,
                     invited_by, captcha_passed, promo_used, level, xp) = parts
                    ud[user_id] = {
                        'last_bonus': last_bonus or None,
                        'stones': int(float(stones)),
                        'username': username,
                        'referral_count': int(referral_count),
                        'invited_by': invited_by if invited_by != 'None' else None,
                        'captcha_passed': captcha_passed == 'True',
                        'promo_used': promo_used == 'True',
                        'level': int(level),
                        'xp': int(xp)
                    }
                elif len(parts) == 8:
                    (user_id, last_bonus, stones, username, referral_count,
                     invited_by, captcha_passed, promo_used) = parts
                    ud[user_id] = {
                        'last_bonus': last_bonus or None,
                        'stones': int(float(stones)),
                        'username': username,
                        'referral_count': int(referral_count),
                        'invited_by': invited_by if invited_by != 'None' else None,
                        'captcha_passed': captcha_passed == 'True',
                        'promo_used': promo_used == 'True',
                        'level': 1,
                        'xp': 0
                    }
    except FileNotFoundError:
        logger.info("Файл user_data.txt не найден.")
    return ud

def save_user_data(ud):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        for user_id, data in ud.items():
            f.write(
                f"{user_id},{data['last_bonus']},{data['stones']},{data['username']},"
                f"{data['referral_count']},{data['invited_by'] if data['invited_by'] else 'None'},"
                f"{data['captcha_passed']},{data['promo_used']},{data['level']},{data['xp']}\n"
            )

def add_xp(user_id, amount, context: ContextTypes.DEFAULT_TYPE):
    if user_id not in user_data:
        return
    old_level = user_data[user_id]['level']
    user_data[user_id]['xp'] += int(amount)
    current_level = user_data[user_id]['level']
    total_reward = 0
    levels_gained = []
    while True:
        needed = xp_for_next_level(current_level)
        if user_data[user_id]['xp'] >= needed:
            user_data[user_id]['xp'] -= needed
            user_data[user_id]['level'] += 1
            new_level = user_data[user_id]['level']
            levels_gained.append(new_level)
            total_reward += get_level_reward(new_level)
            current_level = new_level
        else:
            break
    if levels_gained:
        final_level = user_data[user_id]['level']
        user_data[user_id]['stones'] += total_reward
        save_user_data(user_data)
        if len(levels_gained) == 1:
            message = (
                f"🎉 <b>Поздравляю!</b> 👏\n"
                f"Ты перешёл на: <b>{final_level}</b> уровень\n"
                f"Твоя награда: <b>{total_reward:,}</b> 💎\n"
                f"Теперь ты можешь делать ставки до <b>{get_max_bet_by_level(final_level):,}</b> 💎!"
            )
        else:
            message = (
                f"🔥 <b>Ого! Ты перескочил большое количество уровней!</b>\n"
                f"Твоя суммарная награда: <b>{total_reward:,}</b> 💎\n"
                f"Ты достиг <b>{final_level}</b> уровня!\n"
                f"Макс. ставка: <b>{get_max_bet_by_level(final_level):,}</b> 💎"
            )
        asyncio.create_task(
            context.bot.send_message(chat_id=user_id, text=message, parse_mode='HTML')
        )

def check_bet_limit(user_id, bet):
    level = user_data[user_id]['level']
    max_bet = get_max_bet_by_level(level)
    if bet > max_bet:
        return False, f"🚫 Макс. ставка для уровня {level}: {max_bet:,} 💎"
    return True, ""

def generate_referral_link(user_id):
    return f"https://t.me/ElanoraFM_bot?start={user_id}"

def save_referral_data(referrer_id, username, invited_by, invited_by_id):
    with open(REF_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{datetime.datetime.now().isoformat()} | @{username} | {referrer_id} | @{invited_by} | {invited_by_id}\n")

def log_promo_usage(user_id, promo_code):
    with open(PROMO_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{datetime.datetime.now().isoformat()} | {user_id} | {promo_code}\n")

# === Крестики-нолики: умный бот (минимакс) ===
def check_winner_ttt(board):
    win_patterns = [
        [0,1,2], [3,4,5], [6,7,8],
        [0,3,6], [1,4,7], [2,5,8],
        [0,4,8], [2,4,6]
    ]
    for pattern in win_patterns:
        a, b, c = pattern
        if board[a] == board[b] == board[c] != ' ':
            return board[a]
    if ' ' not in board:
        return 'draw'
    return None

def minimax(board, is_maximizing, player_sym, bot_sym):
    winner = check_winner_ttt(board)
    if winner == bot_sym:
        return 1
    elif winner == player_sym:
        return -1
    elif winner == 'draw':
        return 0
    if is_maximizing:
        best_score = -float('inf')
        for i in range(9):
            if board[i] == ' ':
                board[i] = bot_sym
                score = minimax(board, False, player_sym, bot_sym)
                board[i] = ' '
                best_score = max(score, best_score)
        return best_score
    else:
        best_score = float('inf')
        for i in range(9):
            if board[i] == ' ':
                board[i] = player_sym
                score = minimax(board, True, player_sym, bot_sym)
                board[i] = ' '
                best_score = min(score, best_score)
        return best_score

def bot_move_smart(board, player_sym, bot_sym):
    best_score = -float('inf')
    best_move = None
    for i in range(9):
        if board[i] == ' ':
            board[i] = bot_sym
            score = minimax(board, False, player_sym, bot_sym)
            board[i] = ' '
            if score > best_score:
                best_score = score
                best_move = i
    if best_move is None:
        return random.choice([i for i, x in enumerate(board) if x == ' '])
    return best_move

def create_ttt_keyboard(game_id, player_symbol):
    game = tic_tac_toe_games[game_id]
    board = game['board']
    buttons = []
    for i in range(9):
        if board[i] == ' ':
            buttons.append(InlineKeyboardButton("ㅤ", callback_data=f"ttt_{game_id}_{i}"))
        else:
            buttons.append(InlineKeyboardButton("❌" if board[i] == 'X' else "⭕", callback_data="ttt_noop"))
    return InlineKeyboardMarkup([buttons[i:i+3] for i in range(0, 9, 3)])

# === Клавиатуры ===
def start_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 Ежедневный бонус", callback_data='daily_bonus'),
         InlineKeyboardButton("💎 Баланс", callback_data='balance')],
        [InlineKeyboardButton("🎮 Игры", callback_data='games'),
         InlineKeyboardButton("⭐ Реф. система", callback_data='referral_system')],
        [InlineKeyboardButton("🏆 Уровень", callback_data='level_info'),
         InlineKeyboardButton("ℹ️ Информация", callback_data='bot_info')]
    ])

def level_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎁 Розыгрыш", callback_data='giveaway_info')],
        [InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]
    ])

def games_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎲 Угадай число", callback_data='guess_number_info'),
         InlineKeyboardButton("🪙 Монетка", callback_data='coin_flip_info')],
        [InlineKeyboardButton("📦 Магический Сундук", callback_data='magic_chest_info')],
        [InlineKeyboardButton("💣 Мины", callback_data='mines_info')],
        [InlineKeyboardButton("❌⭕ Крестики-Нолики", callback_data='tic_tac_toe_info')],
        [InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]
    ])

# === Сообщения ===
async def send_balance_message(update: Update, user_id: str):
    data = user_data[user_id]
    text = (
        f"👤 <b>Ваш профиль</b>\n"
        f"Юзернейм: @{data['username']}\n"
        f"💎 <b>Баланс:</b> {data['stones']:,} камушков\n"
        f"🏆 <b>Уровень:</b> {data['level']} (XP: {data['xp']:,} / {xp_for_next_level(data['level']):,})\n"
        f"📤 Для перевода: <code>@{data['username']}</code>"
    )
    await update.message.reply_text(text, parse_mode='HTML')

async def send_balance_message_by_query(query, user_id: str):
    data = user_data[user_id]
    text = (
        f"👤 <b>Ваш профиль</b>\n"
        f"Юзернейм: @{data['username']}\n"
        f"💎 <b>Баланс:</b> {data['stones']:,} камушков\n"
        f"🏆 <b>Уровень:</b> {data['level']} (XP: {data['xp']:,} / {xp_for_next_level(data['level']):,})\n"
        f"📤 Для перевода: <code>@{data['username']}</code>"
    )
    await query.edit_message_text(
        text, parse_mode='HTML',
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]])
    )

async def send_level_info_message(query):
    text = (
        "🏆 <b>Система уровней</b>\n"
        "• Вы получаете опыт (XP) за выигрыши в играх (≈10% от суммы).\n"
        "• Промокоды и рефералы также дают XP!\n"
        "• При наборе нужного XP вы повышаете уровень.\n"
        "<b>Макс. ставки по уровням:</b>\n"
        "• Уровень 1 — 10 000 💎\n"
        "• Уровень 2 — 20 000 💎\n"
        "• Уровень 3 — 30 000 💎\n"
        "• Уровень 4 — 50 000 💎\n"
        "• Уровень 5 — 100 000 💎\n"
        "• Уровень 6 — 500 000 💎\n"
        "• Уровень 7 — 1 000 000 💎\n"
        "• Уровень 8 — 2 000 000 💎\n"
        "• Уровень 9 — 3 000 000 💎\n"
        "• ... и так далее (+1 000 000 за каждый новый уровень!)\n"
        "🎁 <b>Бонусы за уровни:</b> каждый новый уровень даёт камушки!\n"
        "💡 Чем выше уровень — тем больше вы можете ставить!"
    )
    await query.edit_message_text(
        text, parse_mode='HTML',
        reply_markup=level_keyboard()
    )

async def send_giveaway_info(query):
    text = (
        "Приветствую! ☺️\n"
        "Хочу объявить конкурс!\n"
        "Кто первый, на аккаунте получит 10 уровень без помощи кого либо из администраторов, получит подарок от @Albetik за 25 звёзд ⭐\n"
        "Можете конечно, сказать, что это мало, ну а что? Это просто мини бонус почти что 😉\n"
        "Подписывайтесь на телеграмм канал бота: @elanoraFM"
    )
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='level_info')]])
    )

async def send_captcha(update: Update, context: ContextTypes.DEFAULT_TYPE):
    a, b = random.randint(1, 10), random.randint(1, 10)
    op = random.choice(['+', '-'])
    ans = a + b if op == '+' else a - b
    await update.message.reply_text(f"🔢 Пройдите капчу:\n<b>{a} {op} {b} = ?</b>", parse_mode='HTML')
    context.user_data['captcha_answer'] = ans

# === Игры ===
async def start_guess_number_game(update: Update, context: ContextTypes.DEFAULT_TYPE, amount: int):
    user_id = str(update.message.from_user.id)
    target = random.randint(1, 100)
    context.user_data[f'game_{user_id}'] = {
        'active': True,
        'target': target,
        'attempts': 0,
        'bet': amount
    }
    with open(GAME_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{datetime.datetime.now().strftime('%H:%M')} | {user_id} | @{update.message.from_user.username} | {amount} | {target} | 0 | игра активна\n")
    await update.message.reply_text("🔮 Загадано число от 1 до 100!\nОтправьте ваше предположение.")

def calculate_winnings(bet, attempts):
    multipliers = [50, 10, 5, 3, 1.4, 0.8, 0.6, 0.3, 0.1, 0]
    if 1 <= attempts <= len(multipliers):
        return int(bet * multipliers[attempts - 1])
    return 0

async def play_magic_chest(update: Update, context: ContextTypes.DEFAULT_TYPE, amount: int):
    user_id = str(update.message.from_user.id)
    if user_data[user_id]['stones'] < amount:
        await update.message.reply_text("🚫 Недостаточно 💎.")
        return
    user_data[user_id]['stones'] -= amount
    save_user_data(user_data)
    await update.message.reply_text("📦 Открываем магический сундук...")
    await asyncio.sleep(2)
    outcomes = ['bomb', 'empty', 'treasure', 'legendary']
    weights = [40, 35, 20, 5]
    result = random.choices(outcomes, weights=weights, k=1)[0]
    if result == 'bomb':
        message = "💣 <b>Бомба!</b>\nВы потеряли всю ставку!"
        winnings = 0
    elif result == 'empty':
        message = "🌫️ <b>Пусто...</b>\nВозвращаем 50% ставки."
        winnings = int(amount * 0.5)
    elif result == 'treasure':
        message = "💎 <b>Сокровище!</b>\nВы выиграли ×2!"
        winnings = amount * 2
    else:
        message = "✨ <b>ЛЕГЕНДАРНОЕ СОКРОВИЩЕ!</b>\n×5 к ставке! 🎉"
        winnings = amount * 5
    if winnings > 0:
        add_xp(user_id, winnings * 0.1, context)
    user_data[user_id]['stones'] += winnings
    save_user_data(user_data)
    await update.message.reply_text(
        f"{message}\nСтавка: {amount:,} 💎\nВыигрыш: {winnings:,} 💎\n💎 Баланс: {user_data[user_id]['stones']:,}",
        parse_mode='HTML'
    )

# === Мины ===
MINES_MULTIPLIERS = [0.8, 1.2, 1.5, 1.7, 2.1, 2.7, 3.5, 4.8, 5.2, 6.0]
def get_mines_multiplier(opened_count):
    if opened_count <= len(MINES_MULTIPLIERS):
        return MINES_MULTIPLIERS[opened_count - 1]
    else:
        return 6.0 + (opened_count - 10)

def generate_mines_keyboard(game_state):
    buttons = []
    for i in range(25):
        if i in game_state['opened']:
            if i in game_state['bombs']:
                buttons.append(InlineKeyboardButton("💥", callback_data=f"mine_{i}"))
            else:
                buttons.append(InlineKeyboardButton("ㅤ", callback_data=f"mine_{i}"))
        else:
            buttons.append(InlineKeyboardButton("❓", callback_data=f"mine_{i}"))
    keyboard = [buttons[i:i+5] for i in range(0, 25, 5)]
    keyboard.append([InlineKeyboardButton("💰 Забрать выигрыш", callback_data="mines_cashout")])
    return InlineKeyboardMarkup(keyboard)

async def start_mines_game(update: Update, context: ContextTypes.DEFAULT_TYPE, bet: int):
    user_id = str(update.message.from_user.id)
    if user_data[user_id]['stones'] < bet:
        await update.message.reply_text("🚫 Недостаточно 💎.")
        return
    user_data[user_id]['stones'] -= bet
    save_user_data(user_data)
    all_cells = list(range(25))
    bombs = set(random.sample(all_cells, 6))
    game_state = {
        'active': True,
        'bet': bet,
        'bombs': bombs,
        'opened': set(),
        'multiplier': 0.0,
        'chat_id': update.effective_chat.id
    }
    context.user_data[f'mines_{user_id}'] = game_state
    reply_markup = generate_mines_keyboard(game_state)
    msg = await update.message.reply_text(
        "💣 <b>Игра «Мины» началась!</b>\n"
        "Откройте безопасную клетку:\n"
        "──────────────────────",
        parse_mode='HTML',
        reply_markup=reply_markup
    )
    context.user_data[f'mines_{user_id}']['message_id'] = msg.message_id

async def handle_mine_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)
    game_key = f'mines_{user_id}'
    if game_key not in context.user_data:
        await query.edit_message_text("❌ Игра не найдена.")
        return
    game = context.user_data[game_key]
    if not game['active']:
        await query.edit_message_text("❌ Игра завершена.")
        return
    cell = int(query.data.split('_', 1)[1])
    if cell in game['opened']:
        return
    game['opened'].add(cell)
    if cell in game['bombs']:
        game['active'] = False
        game['opened'] = set(range(25))
        reply_markup = generate_mines_keyboard(game)
        await query.edit_message_text(
            "💥 <b>Бомба!</b>\nСтавка сгорела.\n"
            "──────────────────────",
            parse_mode='HTML',
            reply_markup=reply_markup
        )
        return
    opened_count = len(game['opened'])
    mult = get_mines_multiplier(opened_count)
    game['multiplier'] = mult
    current_win = int(game['bet'] * mult)
    reply_markup = generate_mines_keyboard(game)
    await query.edit_message_text(
        f"✅ Открыто клеток: <b>{opened_count}</b>\n"
        f"Текущий выигрыш: <b>{current_win:,}</b> 💎\n"
        "──────────────────────",
        parse_mode='HTML',
        reply_markup=reply_markup
    )

async def handle_mines_cashout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)
    game_key = f'mines_{user_id}'
    if game_key not in context.user_data:
        await query.edit_message_text("❌ Игра не найдена.")
        return
    game = context.user_data[game_key]
    if not game['active']:
        await query.edit_message_text("❌ Игра уже завершена.")
        return
    game['active'] = False
    winnings = int(game['bet'] * game['multiplier'])
    user_data[user_id]['stones'] += winnings
    add_xp(user_id, winnings * 0.1, context)
    save_user_data(user_data)
    await query.edit_message_text(
        f"💰 <b>Вы забрали выигрыш!</b>\n"
        f"Ставка: {game['bet']:,} 💎\n"
        f"Множитель: ×{game['multiplier']:.1f}\n"
        f"Выигрыш: {winnings:,} 💎\n"
        f"Ваш баланс: {user_data[user_id]['stones']:,} 💎",
        parse_mode='HTML'
    )

# === Основной обработчик текста ===
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    text = update.message.text.strip()
    chat = update.effective_chat
    if user_id not in user_data:
        await start(update, context)
        return
    command_processed = False

    # === Крестики-нолики ===
    if any(trig in text.lower() for trig in ['крестики нолики', 'крестики-нолики', 'к н', 'к-н']):
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🤖 Бот", callback_data='ttt_vs_bot')],
            [InlineKeyboardButton("👥 Игрок", callback_data='ttt_vs_player')]
        ])
        await update.message.reply_text("С кем ты собираешься играть?", reply_markup=keyboard)
        command_processed = True
    elif context.user_data.get('ttt_mode') == 'bot':
        if text.isdigit():
            bet = int(text)
            if bet < 10:
                await update.message.reply_text("🚫 Мин. ставка: 10 💎.")
                command_processed = True
                return
            ok, msg = check_bet_limit(user_id, bet)
            if not ok:
                await update.message.reply_text(msg)
            elif user_data[user_id]['stones'] < bet:
                await update.message.reply_text("🚫 Недостаточно 💎.")
            else:
                user_data[user_id]['stones'] -= bet
                save_user_data(user_data)
                game_id = str(uuid.uuid4())[:8]
                symbols = ['X', 'O']
                random.shuffle(symbols)
                player_sym, bot_sym = symbols[0], symbols[1]
                tic_tac_toe_games[game_id] = {
                    'type': 'bot',
                    'player1_id': user_id,
                    'player1_symbol': player_sym,
                    'bot_symbol': bot_sym,
                    'bet': bet,
                    'board': [' '] * 9,
                    'current_turn': 'player' if player_sym == 'X' else 'bot',
                    'chat_id': update.effective_chat.id
                }
                if tic_tac_toe_games[game_id]['current_turn'] == 'bot':
                    move = bot_move_smart(tic_tac_toe_games[game_id]['board'], player_sym, bot_sym)
                    tic_tac_toe_games[game_id]['board'][move] = bot_sym
                    tic_tac_toe_games[game_id]['current_turn'] = 'player'
                board_msg = f"❌⭕ <b>Крестики-Нолики</b>\n"
                board_msg += f"Вы играете за {'❌' if player_sym == 'X' else '⭕'}\n"
                board_msg += f"Ставка: {bet:,} 💎\n"
                board_msg += "Ваш ход!" if tic_tac_toe_games[game_id]['current_turn'] == 'player' else "Ход бота..."
                msg = await update.message.reply_text(
                    board_msg, parse_mode='HTML',
                    reply_markup=create_ttt_keyboard(game_id, player_sym)
                )
                tic_tac_toe_games[game_id]['message_id'] = msg.message_id
                with open(GAME_FILE, 'a', encoding='utf-8') as f:
                    f.write(f"{datetime.datetime.now().strftime('%H:%M')} | {user_id} | @{user_data[user_id]['username']} | TTT vs Bot | {bet} | started\n")
                del context.user_data['ttt_mode']
            command_processed = True
        else:
            await update.message.reply_text("Введите сумму ставки (число).")
            command_processed = True
    elif context.user_data.get('ttt_mode') == 'player':
        if not text.startswith('@') and '@' not in text:
            await update.message.reply_text("Укажите @username игрока.")
            command_processed = True
        else:
            opponent_username = text.strip().lstrip('@')
            opponent_id = None
            for uid, data in user_data.items():
                if data['username'] == opponent_username:
                    opponent_id = uid
                    break
            if opponent_id is None or opponent_id == user_id:
                await update.message.reply_text("🚫 Игрок не найден или вы указали себя.")
            else:
                context.user_data['ttt_opponent_id'] = opponent_id
                context.user_data['ttt_opponent_username'] = opponent_username
                await update.message.reply_text("На какую ставку вы хотите сыграть?\n(Мин. 10 💎)")
                if 'ttt_mode' in context.user_data:
                    del context.user_data['ttt_mode']
            command_processed = True
    elif 'ttt_opponent_id' in context.user_data:
        opponent_id = context.user_data['ttt_opponent_id']
        opponent_username = context.user_data['ttt_opponent_username']
        if text.isdigit():
            bet = int(text)
            if bet < 10:
                await update.message.reply_text("🚫 Мин. ставка: 10 💎.")
                command_processed = True
                return
            ok1, msg1 = check_bet_limit(user_id, bet)
            ok2, msg2 = check_bet_limit(opponent_id, bet)
            if not ok1:
                await update.message.reply_text(msg1)
            elif not ok2:
                await update.message.reply_text(f"У @{opponent_username} лимит ниже: {msg2.split(':')[-1]}")
            elif user_data[user_id]['stones'] < bet or user_data[opponent_id]['stones'] < bet:
                await update.message.reply_text("🚫 У одного из игроков недостаточно 💎.")
            else:
                user_data[user_id]['stones'] -= bet
                user_data[opponent_id]['stones'] -= bet
                save_user_data(user_data)
                game_id = str(uuid.uuid4())[:8]
                pending_invites[opponent_id] = {
                    'challenger_id': user_id,
                    'challenger_username': user_data[user_id]['username'],
                    'opponent_username': opponent_username,
                    'bet': bet,
                    'game_id': game_id
                }
                invite_text = (
                    f"🏆 <b>Приглашение в «Крестики-Нолики»</b>\n"
                    f"Игрок: @{user_data[user_id]['username']}\n"
                    f"Ставка: {bet:,} 💎\n"
                    f"Примите или отклоните вызов!"
                )
                invite_kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ Принять", callback_data=f"ttt_accept_{game_id}"),
                     InlineKeyboardButton("❌ Отклонить", callback_data=f"ttt_reject_{game_id}")]
                ])
                await context.bot.send_message(
                    chat_id=opponent_id,
                    text=invite_text,
                    parse_mode='HTML',
                    reply_markup=invite_kb
                )
                await update.message.reply_text("Приглашение отправлено игроку!")
                if 'ttt_opponent_id' in context.user_data:
                    del context.user_data['ttt_opponent_id']
                if 'ttt_opponent_username' in context.user_data:
                    del context.user_data['ttt_opponent_username']
            command_processed = True
        else:
            await update.message.reply_text("Введите сумму ставки (число).")
            command_processed = True
    elif text.lower().startswith("мины "):
        parts = text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            await update.message.reply_text("💣 Пример: <code>Мины 50</code>", parse_mode='HTML')
        else:
            amount = int(parts[1])
            if amount < 20:
                await update.message.reply_text("🚫 Мин. ставка: 20 💎.")
            else:
                ok, msg = check_bet_limit(user_id, amount)
                if not ok:
                    await update.message.reply_text(msg)
                elif user_data[user_id]['stones'] < amount:
                    await update.message.reply_text("🚫 Недостаточно 💎.")
                else:
                    await start_mines_game(update, context, amount)
        command_processed = True
    elif text == "#":
        await update.message.reply_text(
            "💎 Доступные промокоды:\n"
            "• <code>#извини</code> — +30000 💎\n"
            "• <code>#обнова</code> — +33333 💎 и +4500 XP",
            parse_mode='HTML'
        )
        command_processed = True
    elif text.lower() in ('б', 'баланс', 'уровень', 'lvl', 'level'):
        if text.lower() in ('уровень', 'lvl', 'level'):
            data = user_data[user_id]
            await update.message.reply_text(
                f"🏆 Ваш уровень: <b>{data['level']}</b>\n"
                f"XP: {data['xp']:,} / {xp_for_next_level(data['level']):,}\n"
                "ℹ️ Нажмите «Уровень» в меню для подробной информации.",
                parse_mode='HTML'
            )
        else:
            await send_balance_message(update, user_id)
        command_processed = True
    elif not user_data[user_id]['captcha_passed']:
        if text.isdigit() and int(text) == context.user_data.get('captcha_answer', -1):
            user_data[user_id]['captcha_passed'] = True
            save_user_data(user_data)
            await update.message.reply_text("✅ Капча пройдена!")
            await start(update, context)
        else:
            await update.message.reply_text("❌ Неверно. Попробуйте снова.")
            await send_captcha(update, context)
        command_processed = True
    elif text == "#извини":
        if not user_data[user_id]['promo_used']:
            user_data[user_id]['promo_used'] = True
            user_data[user_id]['stones'] += 30000
            add_xp(user_id, 3000, context)
            log_promo_usage(user_id, "#извини")
            save_user_data(user_data)
            await update.message.reply_text("🎉 Промокод <code>#извини</code> активирован!\n+30000 💎", parse_mode='HTML')
        else:
            await update.message.reply_text("❌ Промокод уже использован.")
        command_processed = True
    elif text == "#обнова":
        used = False
        try:
            with open(PROMO_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) >= 3 and parts[2].strip() == "#обнова" and parts[1].strip() == user_id:
                        used = True
                        break
        except FileNotFoundError:
            pass
        if used:
            await update.message.reply_text("❌ Промокод <code>#обнова</code> уже использован.", parse_mode='HTML')
        else:
            user_data[user_id]['stones'] += 33333
            add_xp(user_id, 4500, context)
            log_promo_usage(user_id, "#обнова")
            save_user_data(user_data)
            await update.message.reply_text(
                "🎉 Промокод <code>#обнова</code> активирован!\n"
                "+33333 💎 и +4500 XP!", parse_mode='HTML'
            )
        command_processed = True
    elif text.startswith(("П ", "Перевод ")):
        parts = text.split(maxsplit=3)
        if len(parts) < 3:
            await update.message.reply_text("🚫 Формат: П @user 100 [коммент]")
        else:
            recipient_username = parts[1].lstrip('@')
            try:
                amount = int(parts[2])
            except ValueError:
                await update.message.reply_text("🚫 Сумма — число.")
                command_processed = True
                return
            recipient_id = None
            for uid, data in user_data.items():
                if data['username'] == recipient_username:
                    recipient_id = uid
                    break
            if recipient_id is None:
                await update.message.reply_text("🚫 Пользователь не найден.")
            elif user_data[user_id]['stones'] < amount:
                await update.message.reply_text("🚫 Недостаточно 💎.")
            else:
                user_data[user_id]['stones'] -= amount
                user_data[recipient_id]['stones'] += amount
                save_user_data(user_data)
                msg = f"💸 Перевод @{recipient_username}: {amount:,} 💎"
                await update.message.reply_text(msg)
                try:
                    await context.bot.send_message(chat_id=recipient_id, text=msg)
                except:
                    pass
        command_processed = True
    elif text.lower().startswith("число "):
        parts = text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            await update.message.reply_text("🔢 Пример: Число 50")
        else:
            amount = int(parts[1])
            if amount < 10:
                await update.message.reply_text("🚫 Мин. ставка 10 💎.")
            else:
                ok, msg = check_bet_limit(user_id, amount)
                if not ok:
                    await update.message.reply_text(msg)
                elif user_data[user_id]['stones'] < amount:
                    await update.message.reply_text("🚫 Недостаточно 💎.")
                else:
                    user_data[user_id]['stones'] -= amount
                    save_user_data(user_data)
                    await start_guess_number_game(update, context, amount)
        command_processed = True
    elif text.lower().startswith("монетка "):
        parts = text.split(maxsplit=3)
        if len(parts) != 3 or not parts[1].isdigit() or parts[2].lower() not in ["орел", "решка"]:
            await update.message.reply_text("🪙 Пример: Монетка 100 орел")
        else:
            amount = int(parts[1])
            if amount < 10:
                await update.message.reply_text("🚫 Мин. ставка 10 💎.")
            else:
                ok, msg = check_bet_limit(user_id, amount)
                if not ok:
                    await update.message.reply_text(msg)
                elif user_data[user_id]['stones'] < amount:
                    await update.message.reply_text("🚫 Недостаточно 💎.")
                else:
                    user_data[user_id]['stones'] -= amount
                    save_user_data(user_data)
                    result = random.choice(["орел", "решка"])
                    if result == parts[2].lower():
                        winnings = int(amount * 1.5)
                        user_data[user_id]['stones'] += winnings
                        add_xp(user_id, winnings * 0.1, context)
                        save_user_data(user_data)
                        await update.message.reply_text(f"🎉 Выигрыш: {winnings:,} 💎\nБаланс: {user_data[user_id]['stones']:,}")
                    else:
                        save_user_data(user_data)
                        await update.message.reply_text(f"😞 Проигрыш: {amount:,} 💎\nБаланс: {user_data[user_id]['stones']:,}")
        command_processed = True
    elif text.lower().startswith("сундук "):
        parts = text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            await update.message.reply_text("📦 Пример: Сундук 50")
        else:
            amount = int(parts[1])
            if amount < 20:
                await update.message.reply_text("🚫 Мин. ставка 20 💎.")
            else:
                ok, msg = check_bet_limit(user_id, amount)
                if not ok:
                    await update.message.reply_text(msg)
                elif user_data[user_id]['stones'] < amount:
                    await update.message.reply_text("🚫 Недостаточно 💎.")
                else:
                    await play_magic_chest(update, context, amount)
        command_processed = True
    elif context.user_data.get(f'game_{user_id}', {}).get('active'):
        game_key = f'game_{user_id}'
        if text.isdigit():
            guess = int(text)
            game = context.user_data[game_key]
            target = game['target']
            game['attempts'] += 1
            if not (1 <= guess <= 100):
                await update.message.reply_text("🔢 От 1 до 100!")
            elif guess < target:
                await update.message.reply_text("📉 Больше!")
            elif guess > target:
                await update.message.reply_text("📈 Меньше!")
            else:
                winnings = calculate_winnings(game['bet'], game['attempts'])
                user_data[user_id]['stones'] += winnings
                add_xp(user_id, winnings * 0.1, context)
                save_user_data(user_data)
                await update.message.reply_text(f"🎉 Угадали! Выигрыш: {winnings:,} 💎\nБаланс: {user_data[user_id]['stones']:,}")
                context.user_data[game_key]['active'] = False
                with open(GAME_FILE, 'a', encoding='utf-8') as f:
                    f.write(f"{datetime.datetime.now().strftime('%H:%M')} | {user_id} | @{user_data[user_id]['username']} | {game['bet']} | {target} | {game['attempts']} | игра завершена\n")
            command_processed = True
        else:
            await update.message.reply_text("🔢 Отправьте число!")
            command_processed = True
    if not command_processed:
        if chat.type == "private":
            await update.message.reply_text(
                "🧐 Похоже, я не понял вашу команду.\n"
                "Вот что вы можете сделать:\n"
                "• Написать <code>Б</code> или <code>Баланс</code> — чтобы посмотреть свой профиль\n"
                "• Написать <code>Уровень</code> — узнать свой прогресс\n"
                "• Сыграть: <code>Число 100</code>, <code>Монетка 50 орел</code>, <code>Сундук 200</code>, <code>Мины 1000</code>, <code>Крестики нолики</code>\n"
                "• Перевести: <code>П @ваш_друг 100</code>\n"
                "• Использовать промокоды: <code>#извини</code> или <code>#обнова</code>\n"
                "Удачи в Эланоре! 🌟",
                parse_mode='HTML'
            )

# === Обработчик кнопок ===
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)

    # Минные клетки
    if query.data.startswith("mine_"):
        await handle_mine_click(update, context)
        return
    if query.data == "mines_cashout":
        await handle_mines_cashout(update, context)
        return

    # Крестики-нолики
    if query.data == 'ttt_vs_bot':
        context.user_data['ttt_mode'] = 'bot'
        await query.edit_message_text("На какую ставку вы хотите сыграть?\n(Мин. 10 💎)")
        return
    if query.data == 'ttt_vs_player':
        context.user_data['ttt_mode'] = 'player'
        await query.edit_message_text("Напишите @username игрока, с которым хотите сыграть:")
        return
    if query.data.startswith('ttt_accept_'):
        game_id = query.data.split('_', 2)[2]
        challenger_data = None
        for opp_id, data in pending_invites.items():
            if data['game_id'] == game_id and opp_id == user_id:
                challenger_data = data
                break
        if not challenger_data:
            await query.edit_message_text("❌ Приглашение не найдено.")
            return
        challenger_id = challenger_data['challenger_id']
        bet = challenger_data['bet']
        del pending_invites[user_id]
        symbols = ['X', 'O']
        random.shuffle(symbols)
        p1_sym, p2_sym = symbols[0], symbols[1]
        tic_tac_toe_games[game_id] = {
            'type': 'player',
            'player1_id': challenger_id,
            'player1_symbol': p1_sym,
            'player2_id': user_id,
            'player2_symbol': p2_sym,
            'bet': bet,
            'board': [' '] * 9,
            'current_turn': 'player1' if p1_sym == 'X' else 'player2'
        }
        for pid, sym, pnum in [(challenger_id, p1_sym, '1'), (user_id, p2_sym, '2')]:
            opponent_id = user_id if pid == challenger_id else challenger_id
            is_current = (pnum == '1' and sym == 'X') or (pnum == '2' and sym == 'O')
            msg_text = (
                f"❌⭕ <b>Крестики-Нолики</b>\n"
                f"Вы играете за {'❌' if sym == 'X' else '⭕'}\n"
                f"Ставка: {bet:,} 💎\n"
                f"Противник: @{user_data[opponent_id]['username']}\n"
                f"{'Ваш ход!' if is_current else 'Ждите ход соперника...'}"
            )
            msg = await context.bot.send_message(
                chat_id=pid,
                text=msg_text,
                parse_mode='HTML',
                reply_markup=create_ttt_keyboard(game_id, sym)
            )
            tic_tac_toe_games[game_id][f'message_id{pnum}'] = msg.message_id
        with open(GAME_FILE, 'a', encoding='utf-8') as f:
            f.write(f"{datetime.datetime.now().strftime('%H:%M')} | {challenger_id} vs {user_id} | TTT vs Player | {bet} | started\n")
        await query.edit_message_text("✅ Игра началась! Посмотрите в чат с ботом.")
        return
    if query.data.startswith('ttt_reject_'):
        game_id = query.data.split('_', 2)[2]
        challenger_data = None
        for opp_id, data in pending_invites.items():
            if data['game_id'] == game_id and opp_id == user_id:
                challenger_data = data
                break
        if challenger_data:
            challenger_id = challenger_data['challenger_id']
            bet = challenger_data['bet']
            user_data[challenger_id]['stones'] += bet
            save_user_data(user_data)
            del pending_invites[user_id]
            await context.bot.send_message(chat_id=challenger_id, text="❌ Игрок отклонил ваш вызов. Ставка возвращена.")
            await query.edit_message_text("Игра отменена.")
        else:
            await query.edit_message_text("❌ Приглашение не найдено.")
        return
    if query.data.startswith('ttt_') and not query.data.startswith('ttt_noop'):
        parts = query.data.split('_', 2)
        if len(parts) != 3:
            return
        game_id = parts[1]
        cell = int(parts[2])
        if game_id not in tic_tac_toe_games:
            await query.edit_message_text("❌ Игра не найдена.")
            return
        game = tic_tac_toe_games[game_id]
        if game['type'] == 'bot':
            if user_id != game['player1_id']:
                await query.answer("❌ Это не ваша игра.", show_alert=True)
                return
            if game['current_turn'] != 'player':
                await query.answer("⏳ Сейчас ход бота.", show_alert=True)
                return
            symbol = game['player1_symbol']
            game['board'][cell] = symbol
            game['current_turn'] = 'bot'
            result = check_winner_ttt(game['board'])
            if result:
                msg_text = "❌⭕ <b>Крестики-Нолики</b>\n"
                if result == 'draw':
                    user_data[user_id]['stones'] += game['bet']
                    msg_text += "🤝 Ничья!\nСтавка возвращена."
                elif (result == 'X' and symbol == 'X') or (result == 'O' and symbol == 'O'):
                    winnings = int(game['bet'] * 1.5)
                    user_data[user_id]['stones'] += winnings
                    add_xp(user_id, winnings * 0.01, context)
                    msg_text += f"🎉 Вы победили!\nВыигрыш: {winnings:,} 💎"
                else:
                    msg_text += "😞 Бот победил.\nСтавка потеряна."
                save_user_data(user_data)
                await query.edit_message_text(msg_text, parse_mode='HTML')
                del tic_tac_toe_games[game_id]
                return
            else:
                move = bot_move_smart(game['board'], symbol, game['bot_symbol'])
                if move is not None:
                    game['board'][move] = game['bot_symbol']
                    result = check_winner_ttt(game['board'])
                    if result:
                        msg_text = "❌⭕ <b>Крестики-Нолики</b>\n"
                        if result == 'draw':
                            user_data[user_id]['stones'] += game['bet']
                            msg_text += "🤝 Ничья!\nСтавка возвращена."
                        elif (result == 'X' and game['bot_symbol'] == 'X') or (result == 'O' and game['bot_symbol'] == 'O'):
                            msg_text += "😞 Бот победил.\nСтавка потеряна."
                        else:
                            winnings = int(game['bet'] * 1.5)
                            user_data[user_id]['stones'] += winnings
                            add_xp(user_id, winnings * 0.01, context)
                            msg_text += f"🎉 Вы победили!\nВыигрыш: {winnings:,} 💎"
                        save_user_data(user_data)
                        await query.edit_message_text(msg_text, parse_mode='HTML')
                        del tic_tac_toe_games[game_id]
                        return
                    else:
                        game['current_turn'] = 'player'
                reply_markup = create_ttt_keyboard(game_id, symbol)
                await query.edit_message_reply_markup(reply_markup=reply_markup)
                return
        else:
            if user_id not in [game['player1_id'], game['player2_id']]:
                await query.answer("❌ Это не ваша игра.", show_alert=True)
                return
            is_player1 = user_id == game['player1_id']
            current_sym = game['player1_symbol'] if is_player1 else game['player2_symbol']
            expected_turn = 'player1' if is_player1 else 'player2'
            if game['current_turn'] != expected_turn:
                await query.answer("⏳ Сейчас ход соперника.", show_alert=True)
                return
            game['board'][cell] = current_sym
            game['current_turn'] = 'player2' if expected_turn == 'player1' else 'player1'
            result = check_winner_ttt(game['board'])
            if result:
                p1_id = game['player1_id']
                p2_id = game['player2_id']
                bet = game['bet']
                if result == 'draw':
                    user_data[p1_id]['stones'] += bet
                    user_data[p2_id]['stones'] += bet
                    result_msg = "🤝 Ничья!\nСтавки возвращены."
                else:
                    winner_id = p1_id if (result == 'X' and game['player1_symbol'] == 'X') or (result == 'O' and game['player1_symbol'] == 'O') else p2_id
                    loser_id = p2_id if winner_id == p1_id else p1_id
                    winnings = int(bet * 1.8)
                    user_data[winner_id]['stones'] += winnings
                    add_xp(winner_id, winnings * 0.01, context)
                    result_msg = f"🏆 Победил @{user_data[winner_id]['username']}!\nВыигрыш: {winnings:,} 💎"
                save_user_data(user_data)
                for pid in [p1_id, p2_id]:
                    await context.bot.send_message(
                        chat_id=pid,
                        text=f"❌⭕ <b>Крестики-Нолики</b>\n{result_msg}",
                        parse_mode='HTML'
                    )
                del tic_tac_toe_games[game_id]
                return
            else:
                for pid, sym, pnum in [(p1_id, game['player1_symbol'], '1'), (p2_id, game['player2_symbol'], '2')]:
                    opponent_id = p2_id if pid == p1_id else p1_id
                    is_current = (game['current_turn'] == 'player1' and pid == p1_id) or (game['current_turn'] == 'player2' and pid == p2_id)
                    msg_text = (
                        f"❌⭕ <b>Крестики-Нолики</b>\n"
                        f"Вы играете за {'❌' if sym == 'X' else '⭕'}\n"
                        f"Ставка: {bet:,} 💎\n"
                        f"Противник: @{user_data[opponent_id]['username']}\n"
                        f"{'Ваш ход!' if is_current else 'Ждите ход соперника...'}"
                    )
                    try:
                        await context.bot.edit_message_text(
                            chat_id=pid,
                            message_id=game[f'message_id{pnum}'],
                            text=msg_text,
                            parse_mode='HTML',
                            reply_markup=create_ttt_keyboard(game_id, sym)
                        )
                    except:
                        pass
                return
        return

    # Основное меню
    if user_id not in user_data:
        await query.edit_message_text("⚠️ Напишите /start")
        return
    if query.data == 'balance':
        await send_balance_message_by_query(query, user_id)
    elif query.data == 'level_info':
        await send_level_info_message(query)
    elif query.data == 'giveaway_info':
        await send_giveaway_info(query)
    elif query.data == 'daily_bonus':
        now = datetime.datetime.now()
        last = user_data[user_id]['last_bonus']
        if last is None or (now - datetime.datetime.fromisoformat(last)) >= datetime.timedelta(days=1):
            user_data[user_id]['last_bonus'] = now.isoformat()
            user_data[user_id]['stones'] += 2000
            save_user_data(user_data)
            await query.edit_message_text("✅ +2000 💎!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]]))
        else:
            last_dt = datetime.datetime.fromisoformat(last)
            remaining = datetime.timedelta(days=1) - (now - last_dt)
            hours = remaining.seconds // 3600
            await query.edit_message_text(f"⏳ Через {remaining.days} д {hours} ч", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]]))
    elif query.data == 'referral_system':
        invited = user_data[user_id]['invited_by'] or "никто"
        text = f"⭐ Реф. система\nВас пригласил: @{invited}\nРефералов: {user_data[user_id]['referral_count']}"
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔗 Ссылка", callback_data='get_referral_link'), InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]]))
    elif query.data == 'get_referral_link':
        link = generate_referral_link(user_id)
        await query.edit_message_text(f"Ссылка:\n<code>{link}</code>", parse_mode='HTML', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='referral_system')]]))
    elif query.data == 'games':
        await query.edit_message_text("🎮 Выберите игру:", reply_markup=games_keyboard())
    elif query.data == 'guess_number_info':
        await query.edit_message_text("🔢 Угадайте число от 1 до 100.\nВыигрыш — до ×50!\nКак играть: напишите <code>Число [ставка]</code>", parse_mode='HTML', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='games')]]))
    elif query.data == 'coin_flip_info':
        await query.edit_message_text("🪙 Ставка на орёл/решку.\nВыигрыш ×1.5.\nКак играть: <code>Монетка [ставка] [орел/решка]</code>", parse_mode='HTML', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='games')]]))
    elif query.data == 'magic_chest_info':
        await query.edit_message_text("📦 Магический сундук!\n💣 Бомба (40%)\n🌫️ Пусто (35%)\n💎 ×2 (20%)\n✨ ×5 (5%)\nКак играть: <code>Сундук [ставка]</code>", parse_mode='HTML', reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='games')]]))
    elif query.data == 'mines_info':
        await query.edit_message_text(
            "💣 <b>Мины</b>\n"
            "Поле 5×5. Среди 25 клеток — <b>6 бомб</b>!\n"
            "<b>Правила:</b>\n"
            "• Открывайте пустые клетки — выигрыш растёт\n"
            "• Попали на бомбу — ставка сгорает\n"
            "• Можно забрать выигрыш в любой момент\n"
            "<b>Множители:</b>\n"
            "1 — ×0.8\n2 — ×1.2\n3 — ×1.5\n4 — ×1.7\n"
            "5 — ×2.1\n6 — ×2.7\n7 — ×3.5\n8 — ×4.8\n"
            "9 — ×5.2\n10+ — +1 за каждую новую\n"
            "<b>Как играть:</b> напишите <code>Мины [ставка]</code>\n"
            "Мин. ставка: 20 💎",
            parse_mode='HTML',
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='games')]])
        )
    elif query.data == 'tic_tac_toe_info':
        await query.edit_message_text(
            "❌⭕ <b>Крестики-Нолики</b>\n"
            "Играйте с ботом или другим игроком!\n"
            "• Победа над ботом — ×1.5\n"
            "• Победа над игроком — ×1.8\n"
            "• Ничья — возврат ставки\n"
            "<b>Как играть:</b> напишите <code>Крестики нолики</code>, <code>К-Н</code> и т.д.",
            parse_mode='HTML',
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='games')]])
        )
    elif query.data == 'bot_info':
        await query.edit_message_text("🤖 Бот проекта FriendMain\nКанал: https://t.me/elanoraFM ", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_start')]]))
    elif query.data == 'back_to_start':
        await query.edit_message_text("✨ Добро пожаловать в Эланору!\nВыберите действие:", reply_markup=start_keyboard())

# === /start ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    username = update.message.from_user.username or f"user{user_id}"
    if user_id not in user_data:
        user_data[user_id] = {
            'last_bonus': None,
            'stones': 0,
            'username': username,
            'referral_count': 0,
            'invited_by': None,
            'captcha_passed': False,
            'promo_used': False,
            'level': 1,
            'xp': 0
        }
        save_user_data(user_data)
        await update.message.reply_text("👋 Привет! Добро пожаловать в Эланору!")
    if context.args:
        referrer_id = context.args[0]
        if referrer_id in user_data and user_data[user_id]['invited_by'] is None:
            user_data[user_id]['invited_by'] = user_data[referrer_id]['username']
            user_data[referrer_id]['referral_count'] += 1
            user_data[referrer_id]['stones'] += 10000
            add_xp(referrer_id, 1000, context)
            save_user_data(user_data)
            save_referral_data(referrer_id, user_data[referrer_id]['username'], username, user_id)
            try:
                await context.bot.send_message(chat_id=referrer_id, text=f"🎉 Новый реферал! @{username}\n+10000 💎")
            except:
                pass
    if not user_data[user_id]['captcha_passed']:
        await send_captcha(update, context)
    else:
        await update.message.reply_text(
            "✨ Добро пожаловать в Эланору!\nВыберите действие:",
            reply_markup=start_keyboard()
        )

# === Запуск ===
def main():
    global user_data
    user_data = load_user_data()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "8371271947:AAGlAuBYwZvBajeNSQqeUWuieUtijVbbEdE")
    app = (
        ApplicationBuilder()
        .token(token)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(30)
        .pool_timeout(30)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.add_handler(CallbackQueryHandler(button))
    logger.info("✅ Бот запущен!")
    app.run_polling()

if __name__ == '__main__':
    main()