# -*- coding: utf-8 -*-
"""
DUEL QUIZ BOT — Tabiiy fanlar bo'yicha bilim sinovi boti
==========================================================
Kutubxona: aiogram 3.x
Ma'lumotlar bazasi: SQLite (aiosqlite)

REJIMLAR:
  - SOLO      : foydalanuvchi faqat o'zining eski rekordi bilan bellashadi
  - DUEL      : 1v1 duel, taklif havolasi orqali
  - MULTI     : 2+ ishtirokchili lobби-duel, umumiy reyting

ASOSIY FUNKSIYALAR (20+):
  1.  /start va ro'yxatdan o'tish
  2.  Til tanlash (UZ / RU) — to'liq lokalizatsiya
  3.  Fan tanlash (Fizika, Kimyo, Biologiya, Matematika, Astronomiya, Geografiya)
  4.  SOLO rejim va shaxsiy rekordlar
  5.  Shaxsiy rekordni avtomatik yangilash
  6.  1v1 DUEL yaratish va taklif havolasi (deep link)
  7.  Ko'p kishilik (MULTI) lobbi yaratish
  8.  Lobbiga deep link orqali qo'shilish
  9.  Sinxron savol yuborish barcha ishtirokchilarga
  10. Vaqt bo'yicha bonus ball tizimi
  11. Avtomatik vaqt tugashi (timeout) va keyingi savolga o'tish
  12. G'olibni aniqlash va natijalar jadvali
  13. Reyting (ELO-simon) tizimi — g'alaba/mag'lubiyat
  14. Global reyting jadvali (TOP o'yinchilar)
  15. Shaxsiy profil va statistika
  16. Yutuqlar (Achievements) tizimi
  17. Referal (do'st taklif qilish) tizimi va bonus ball
  18. Admin panel: statistika
  19. Admin panel: barcha foydalanuvchilarga xabar yuborish (broadcast)
  20. Admin panel: yangi savol qo'shish (UZ/RU, 4 variant, qiyinlik darajasi)
  21. Admin panel: savollar ro'yxati va o'chirish
  22. Admin panel: foydalanuvchini ban/unban qilish
  23. Admin bilan bog'lanish (yordam) va admin javob tizimi
  24. Tilni istalgan vaqt almashtirish — barcha menyular yangi tilda chiqadi
  25. Qiyinlik darajalariga bo'lingan savollar banki (easy/medium/hard)
"""

import asyncio
import json
import logging
import os
import random
import time
from datetime import datetime

import aiosqlite
from aiogram import Bot, Dispatcher, Router, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ============================================================
# SOZLAMALAR / CONFIG
# ============================================================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "123456789").split(",") if x.strip()]
DB_PATH = os.getenv("DB_PATH", "duel_bot.db")

QUESTIONS_PER_ROUND = 5      # har bir o'yinda nechta savol
QUESTION_TIMEOUT = 15        # sekund — duel/multi uchun
SOLO_TIMEOUT = 20            # sekund — solo uchun

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("duel_bot")

# ============================================================
# LOKALIZATSIYA / i18n
# ============================================================
TEXTS = {
    "uz": {
        "welcome": "🧠 <b>Duel Quiz Bot</b>ga xush kelibsiz!\n\nBu botda siz tabiiy fanlar bo'yicha bilimingizni sinab ko'rasiz, do'stlaringiz bilan duel o'ynaysiz va reytingda yuqoriga chiqasiz.\n\nAvval tilni tanlang 👇",
        "lang_set": "✅ Til o'zbek tiliga o'rnatildi.",
        "main_menu": "🏠 <b>Asosiy menyu</b>\n\nQuyidagilardan birini tanlang:",
        "btn_solo": "🎯 Solo rejim",
        "btn_duel": "⚔️ Duel (1v1)",
        "btn_multi": "👥 Ko'p kishilik duel",
        "btn_rating": "🏆 Reyting",
        "btn_profile": "👤 Profil",
        "btn_lang": "🌐 Til / Язык",
        "btn_help": "🆘 Admin bilan bog'lanish",
        "btn_admin": "🛠 Admin panel",
        "choose_subject": "📚 Fanni tanlang:",
        "choose_difficulty": "🎚 Qiyinlik darajasini tanlang:",
        "diff_easy": "🟢 Oson",
        "diff_medium": "🟡 O'rta",
        "diff_hard": "🔴 Qiyin",
        "diff_mixed": "🔀 Aralash",
        "no_questions": "😕 Ushbu fan/daraja uchun savollar hali qo'shilmagan.",
        "solo_start": "🎯 SOLO rejim: <b>{subject}</b>\nSizning eski rekordingiz: {score} ball / {time}s\n\nBoshlaymiz!",
        "question_header": "❓ Savol {cur}/{total} ({left}s)",
        "correct": "✅ To'g'ri!",
        "wrong": "❌ Noto'g'ri! To'g'ri javob: <b>{answer}</b>",
        "timeout": "⏰ Vaqt tugadi!",
        "solo_result": (
            "🏁 <b>Natija</b>\n\n"
            "Ball: <b>{score}</b>\n"
            "To'g'ri javoblar: {correct}/{total}\n"
            "Sarflangan vaqt: {time}s\n\n"
            "{record_msg}"
        ),
        "new_record": "🎉 Yangi shaxsiy rekord o'rnatildi!",
        "no_new_record": "Eski rekord: {score} ball. Bu safar uni yangilay olmadingiz, urinishda davom eting!",
        "duel_created": (
            "⚔️ Duel yaratildi!\nFan: <b>{subject}</b>\n\n"
            "Do'stingizni taklif qilish uchun quyidagi havolani yuboring:\n{link}\n\n"
            "Ishtirokchilar: {count}/2"
        ),
        "multi_created": (
            "👥 Ko'p kishilik duel lobbisi yaratildi!\nFan: <b>{subject}</b>\n\n"
            "Do'stlaringizni taklif qiling:\n{link}\n\n"
            "Ishtirokchilar ({count}): {players}\n\n"
            "Kamida 2 kishi yig'ilgach, \"Boshlash\" tugmasini bosing."
        ),
        "btn_start_match": "▶️ Boshlash",
        "joined_match": "✅ Siz duelga qo'shildingiz!",
        "already_in_match": "⚠️ Siz allaqachon shu o'yindasiz.",
        "match_full_or_gone": "⚠️ Bu duel topilmadi yoki allaqachon boshlangan/tugagan.",
        "opponent_joined": "🔔 {name} duelingizga qo'shildi!",
        "match_not_enough": "⚠️ Boshlash uchun kamida 2 ishtirokchi kerak.",
        "only_host_can_start": "⚠️ Faqat o'yin yaratuvchisi boshlashi mumkin.",
        "match_starting": "🚀 O'yin boshlanmoqda! Fan: <b>{subject}</b>. Diqqat bilan javob bering!",
        "waiting_others": "⌛ Boshqa ishtirokchilar javob bermoqda...",
        "match_finished_title": "🏁 <b>O'yin yakunlandi!</b>\n\n",
        "place_line": "{medal} {place}. {name} — {score} ball ({correct}/{total} to'g'ri)\n",
        "rating_change": "\n📈 Reytingingiz: {old} → {new} ({delta})",
        "profile_title": "👤 <b>Profilingiz</b>",
        "profile_body": (
            "\n\nIsm: {name}\n"
            "Reyting: <b>{rating}</b>\n"
            "G'alabalar: {wins} | Mag'lubiyatlar: {losses}\n"
            "O'yinlar soni: {matches}\n"
            "Yutuqlar: {achievements}\n\n"
            "🔗 Referal havolangiz:\n{ref_link}"
        ),
        "solo_records_title": "\n\n📊 <b>Solo rekordlar:</b>\n",
        "no_records": "Hali solo o'yin o'ynamagansiz.",
        "rating_title": "🏆 <b>TOP-10 reyting</b>\n\n",
        "rating_line": "{medal} {place}. {name} — {rating} ball\n",
        "help_prompt": "✍️ Savolingiz yoki muammoingizni yozing, adminlarga yuboraman.",
        "help_sent": "✅ Xabaringiz adminlarga yuborildi. Tez orada javob berishadi!",
        "admin_reply_prompt": "✍️ Foydalanuvchiga javob yozing:",
        "admin_reply_sent": "✅ Javob yuborildi.",
        "user_got_reply": "📩 <b>Admin javobi:</b>\n{text}",
        "banned": "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.",
        "back": "⬅️ Ortga",
        "cancel": "❌ Bekor qilish",
        "cancelled": "Bekor qilindi.",
        "admin_menu": "🛠 <b>Admin panel</b>",
        "admin_stats_btn": "📊 Statistika",
        "admin_broadcast_btn": "📢 Xabar yuborish",
        "admin_addq_btn": "➕ Savol qo'shish",
        "admin_listq_btn": "📋 Savollar ro'yxati",
        "admin_ban_btn": "🚫 Ban/Unban",
        "admin_stats": (
            "📊 <b>Statistika</b>\n\n"
            "Foydalanuvchilar: {users}\n"
            "Savollar bazasi: {questions}\n"
            "O'tkazilgan o'yinlar: {matches}\n"
            "Bloklangan foydalanuvchilar: {banned}"
        ),
        "broadcast_prompt": "📢 Barcha foydalanuvchilarga yuboriladigan xabarni kiriting:",
        "broadcast_sent": "✅ Xabar {count} ta foydalanuvchiga yuborildi.",
        "addq_subject": "➕ Savol qo'shish — fanni tanlang:",
        "addq_difficulty": "Qiyinlik darajasini tanlang:",
        "addq_q_uz": "Savol matnini <b>o'zbek</b> tilida yozing:",
        "addq_q_ru": "Endi savol matnini <b>rus</b> tilida yozing:",
        "addq_opt_uz": "{n}-variantni (UZ) yozing:",
        "addq_opt_ru": "{n}-variantni (RU) yozing:",
        "addq_correct": "To'g'ri javobni tanlang:",
        "addq_done": "✅ Savol muvaffaqiyatli qo'shildi!",
        "ban_prompt": "🚫 Ban/Unban qilmoqchi bo'lgan foydalanuvchi ID sini yuboring:",
        "ban_done": "✅ Foydalanuvchi holati o'zgartirildi: {status}",
        "user_not_found": "⚠️ Foydalanuvchi topilmadi.",
        "not_admin": "⛔ Bu buyruq faqat adminlar uchun.",
        "invite_deep_link_hint": "Havolani bosgan har bir kishi avtomatik ravishda o'yinga qo'shiladi.",
    },
    "ru": {
        "welcome": "🧠 Добро пожаловать в <b>Duel Quiz Bot</b>!\n\nЗдесь вы проверите свои знания по естественным наукам, сыграете дуэль с друзьями и подниметесь в рейтинге.\n\nСначала выберите язык 👇",
        "lang_set": "✅ Язык установлен: русский.",
        "main_menu": "🏠 <b>Главное меню</b>\n\nВыберите один из пунктов:",
        "btn_solo": "🎯 Соло-режим",
        "btn_duel": "⚔️ Дуэль (1v1)",
        "btn_multi": "👥 Групповая дуэль",
        "btn_rating": "🏆 Рейтинг",
        "btn_profile": "👤 Профиль",
        "btn_lang": "🌐 Til / Язык",
        "btn_help": "🆘 Связаться с админом",
        "btn_admin": "🛠 Админ-панель",
        "choose_subject": "📚 Выберите предмет:",
        "choose_difficulty": "🎚 Выберите уровень сложности:",
        "diff_easy": "🟢 Лёгкий",
        "diff_medium": "🟡 Средний",
        "diff_hard": "🔴 Сложный",
        "diff_mixed": "🔀 Смешанный",
        "no_questions": "😕 Для этого предмета/уровня пока нет вопросов.",
        "solo_start": "🎯 СОЛО режим: <b>{subject}</b>\nВаш прошлый рекорд: {score} очк. / {time}с\n\nНачинаем!",
        "question_header": "❓ Вопрос {cur}/{total} ({left}с)",
        "correct": "✅ Правильно!",
        "wrong": "❌ Неправильно! Верный ответ: <b>{answer}</b>",
        "timeout": "⏰ Время вышло!",
        "solo_result": (
            "🏁 <b>Результат</b>\n\n"
            "Очки: <b>{score}</b>\n"
            "Правильных ответов: {correct}/{total}\n"
            "Затраченное время: {time}с\n\n"
            "{record_msg}"
        ),
        "new_record": "🎉 Установлен новый личный рекорд!",
        "no_new_record": "Прошлый рекорд: {score} очк. На этот раз не удалось его побить, попробуйте ещё раз!",
        "duel_created": (
            "⚔️ Дуэль создана!\nПредмет: <b>{subject}</b>\n\n"
            "Отправьте эту ссылку другу, чтобы пригласить его:\n{link}\n\n"
            "Участники: {count}/2"
        ),
        "multi_created": (
            "👥 Создано лобби групповой дуэли!\nПредмет: <b>{subject}</b>\n\n"
            "Пригласите друзей:\n{link}\n\n"
            "Участники ({count}): {players}\n\n"
            "Когда соберётся хотя бы 2 человека, нажмите «Начать»."
        ),
        "btn_start_match": "▶️ Начать",
        "joined_match": "✅ Вы присоединились к дуэли!",
        "already_in_match": "⚠️ Вы уже в этой игре.",
        "match_full_or_gone": "⚠️ Дуэль не найдена или уже началась/завершена.",
        "opponent_joined": "🔔 {name} присоединился к вашей дуэли!",
        "match_not_enough": "⚠️ Для старта нужно минимум 2 участника.",
        "only_host_can_start": "⚠️ Начать игру может только создатель.",
        "match_starting": "🚀 Игра начинается! Предмет: <b>{subject}</b>. Отвечайте внимательно!",
        "waiting_others": "⌛ Ждём ответов других участников...",
        "match_finished_title": "🏁 <b>Игра завершена!</b>\n\n",
        "place_line": "{medal} {place}. {name} — {score} очк. ({correct}/{total} верно)\n",
        "rating_change": "\n📈 Ваш рейтинг: {old} → {new} ({delta})",
        "profile_title": "👤 <b>Ваш профиль</b>",
        "profile_body": (
            "\n\nИмя: {name}\n"
            "Рейтинг: <b>{rating}</b>\n"
            "Побед: {wins} | Поражений: {losses}\n"
            "Игр сыграно: {matches}\n"
            "Достижения: {achievements}\n\n"
            "🔗 Ваша реферальная ссылка:\n{ref_link}"
        ),
        "solo_records_title": "\n\n📊 <b>Соло-рекорды:</b>\n",
        "no_records": "Вы ещё не играли в соло-режиме.",
        "rating_title": "🏆 <b>ТОП-10 рейтинга</b>\n\n",
        "rating_line": "{medal} {place}. {name} — {rating} очк.\n",
        "help_prompt": "✍️ Напишите ваш вопрос или проблему, я передам админам.",
        "help_sent": "✅ Ваше сообщение отправлено админам. Скоро вам ответят!",
        "admin_reply_prompt": "✍️ Напишите ответ пользователю:",
        "admin_reply_sent": "✅ Ответ отправлен.",
        "user_got_reply": "📩 <b>Ответ администратора:</b>\n{text}",
        "banned": "🚫 Вы заблокированы в этом боте.",
        "back": "⬅️ Назад",
        "cancel": "❌ Отмена",
        "cancelled": "Отменено.",
        "admin_menu": "🛠 <b>Админ-панель</b>",
        "admin_stats_btn": "📊 Статистика",
        "admin_broadcast_btn": "📢 Рассылка",
        "admin_addq_btn": "➕ Добавить вопрос",
        "admin_listq_btn": "📋 Список вопросов",
        "admin_ban_btn": "🚫 Бан/Разбан",
        "admin_stats": (
            "📊 <b>Статистика</b>\n\n"
            "Пользователей: {users}\n"
            "Вопросов в базе: {questions}\n"
            "Сыграно игр: {matches}\n"
            "Заблокировано пользователей: {banned}"
        ),
        "broadcast_prompt": "📢 Введите сообщение для рассылки всем пользователям:",
        "broadcast_sent": "✅ Сообщение отправлено {count} пользователям.",
        "addq_subject": "➕ Добавление вопроса — выберите предмет:",
        "addq_difficulty": "Выберите уровень сложности:",
        "addq_q_uz": "Введите текст вопроса на <b>узбекском</b>:",
        "addq_q_ru": "Теперь введите текст вопроса на <b>русском</b>:",
        "addq_opt_uz": "Введите вариант {n} (UZ):",
        "addq_opt_ru": "Введите вариант {n} (RU):",
        "addq_correct": "Выберите правильный ответ:",
        "addq_done": "✅ Вопрос успешно добавлен!",
        "ban_prompt": "🚫 Отправьте ID пользователя, которого хотите забанить/разбанить:",
        "ban_done": "✅ Статус пользователя изменён: {status}",
        "user_not_found": "⚠️ Пользователь не найден.",
        "not_admin": "⛔ Эта команда только для админов.",
        "invite_deep_link_hint": "Каждый, кто откроет ссылку, автоматически присоединится к игре.",
    },
}


def t(lang: str, key: str, **kwargs) -> str:
    txt = TEXTS.get(lang, TEXTS["uz"]).get(key, key)
    return txt.format(**kwargs) if kwargs else txt


SUBJECT_NAMES = {
    "physics": {"uz": "⚛️ Fizika", "ru": "⚛️ Физика"},
    "chemistry": {"uz": "🧪 Kimyo", "ru": "🧪 Химия"},
    "biology": {"uz": "🧬 Biologiya", "ru": "🧬 Биология"},
    "math": {"uz": "➗ Matematika", "ru": "➗ Математика"},
    "astronomy": {"uz": "🪐 Astronomiya", "ru": "🪐 Астрономия"},
    "geography": {"uz": "🌍 Geografiya", "ru": "🌍 География"},
}

DIFF_KEY = {"easy": "diff_easy", "medium": "diff_medium", "hard": "diff_hard", "mixed": "diff_mixed"}

ACHIEVEMENTS = {
    "first_solo": {"uz": "🥇 Birinchi solo", "ru": "🥇 Первое соло"},
    "perfect_solo": {"uz": "💯 Xatosiz solo", "ru": "💯 Идеальное соло"},
    "first_duel_win": {"uz": "⚔️ Birinchi g'alaba", "ru": "⚔️ Первая победа"},
    "wins_5": {"uz": "🔥 5 g'alaba", "ru": "🔥 5 побед"},
    "wins_10": {"uz": "🚀 10 g'alaba", "ru": "🚀 10 побед"},
    "wins_25": {"uz": "👑 25 g'alaba", "ru": "👑 25 побед"},
    "multiplayer_champion": {"uz": "🏆 Ko'p kishilik chempion", "ru": "🏆 Чемпион группы"},
}

MEDALS = ["🥇", "🥈", "🥉"]

# ============================================================
# SAVOLLAR BANKI (SEED DATA)
# ============================================================
# har biri: (subject_code, difficulty, q_uz, q_ru, [4 variant uz], [4 variant ru], correct_index)
SEED_QUESTIONS = [
    ("physics", "easy", "Yorug'lik tezligi vakuumda taxminan nechaga teng?",
     "Чему приблизительно равна скорость света в вакууме?",
     ["300 000 km/s", "150 000 km/s", "3 000 km/s", "30 000 km/s"],
     ["300 000 км/с", "150 000 км/с", "3 000 км/с", "30 000 км/с"], 0),
    ("physics", "easy", "Kuchning SI birligi qanday ataladi?",
     "Как называется единица измерения силы в СИ?",
     ["Nyuton", "Joul", "Vatt", "Paskal"],
     ["Ньютон", "Джоуль", "Ватт", "Паскаль"], 0),
    ("physics", "medium", "Erkin tushish tezlanishi (g) taxminan nechaga teng?",
     "Чему приблизительно равно ускорение свободного падения (g)?",
     ["9.8 m/s²", "8.9 m/s²", "10.5 m/s²", "7.2 m/s²"],
     ["9,8 м/с²", "8,9 м/с²", "10,5 м/с²", "7,2 м/с²"], 0),
    ("physics", "medium", "Om qonuniga ko'ra, kuchlanish (U) formulasi qanday?",
     "Согласно закону Ома, чему равно напряжение (U)?",
     ["U = I·R", "U = I/R", "U = R/I", "U = I+R"],
     ["U = I·R", "U = I/R", "U = R/I", "U = I+R"], 0),
    ("physics", "hard", "Fotoeffekt hodisasini nazariy jihatdan kim tushuntirgan?",
     "Кто дал теоретическое объяснение явлению фотоэффекта?",
     ["Albert Eynshteyn", "Isaak Nyuton", "Maykl Faradey", "Nils Bor"],
     ["Альберт Эйнштейн", "Исаак Ньютон", "Майкл Фарадей", "Нильс Бор"], 0),
    ("physics", "hard", "Plank doimiysi qaysi hodisada muhim rol o'ynaydi?",
     "В каком явлении важную роль играет постоянная Планка?",
     ["Kvant mexanikasi", "Klassik mexanika", "Termodinamika", "Gidrodinamika"],
     ["Квантовая механика", "Классическая механика", "Термодинамика", "Гидродинамика"], 0),

    ("chemistry", "easy", "Suvning kimyoviy formulasi qanday?",
     "Какова химическая формула воды?",
     ["H2O", "CO2", "O2", "NaCl"],
     ["H2O", "CO2", "O2", "NaCl"], 0),
    ("chemistry", "easy", "Davriy jadvalda eng yengil element qaysi?",
     "Какой элемент самый лёгкий в периодической таблице?",
     ["Vodorod", "Geliy", "Litiy", "Kislorod"],
     ["Водород", "Гелий", "Литий", "Кислород"], 0),
    ("chemistry", "medium", "Osh tuzining kimyoviy nomi qanday?",
     "Как называется поваренная соль по-химически?",
     ["Natriy xlorid", "Kaliy xlorid", "Natriy karbonat", "Kaltsiy xlorid"],
     ["Хлорид натрия", "Хлорид калия", "Карбонат натрия", "Хлорид кальция"], 0),
    ("chemistry", "medium", "pH shkalasi nimani ko'rsatadi?",
     "Что показывает шкала pH?",
     ["Muhitning kislotalik darajasini", "Haroratni", "Bosimni", "Zichlikni"],
     ["Уровень кислотности среды", "Температуру", "Давление", "Плотность"], 0),
    ("chemistry", "hard", "Mendeleyev davriy jadvalni qaysi asosda tuzgan?",
     "На какой основе Менделеев построил периодическую таблицу?",
     ["Atom massasi va xossalar davriyligi", "Elementlarning rangi", "Elementlarning hidi", "Elementlarning zichligi"],
     ["Атомная масса и периодичность свойств", "Цвет элементов", "Запах элементов", "Плотность элементов"], 0),
    ("chemistry", "hard", "Kovalent bog' qanday hosil bo'ladi?",
     "Как образуется ковалентная связь?",
     ["Elektron juftlarini birgalikda ishlatish orqali", "Elektron to'liq berish orqali", "Proton almashish orqali", "Neytron almashish orqali"],
     ["За счёт обобществления пар электронов", "За счёт полной отдачи электрона", "За счёт обмена протонами", "За счёт обмена нейтронами"], 0),

    ("biology", "easy", "Inson tanasidagi eng katta organ qaysi?",
     "Какой орган в теле человека самый большой?",
     ["Teri", "Jigar", "Miya", "O'pka"],
     ["Кожа", "Печень", "Мозг", "Лёгкие"], 0),
    ("biology", "easy", "Fotosintez jarayoni qayerda sodir bo'ladi?",
     "Где происходит процесс фотосинтеза?",
     ["Xloroplastda", "Mitoxondriyada", "Yadroda", "Ribosomada"],
     ["В хлоропласте", "В митохондрии", "В ядре", "В рибосоме"], 0),
    ("biology", "medium", "DNK molekulasi qanday shaklga ega?",
     "Какую форму имеет молекула ДНК?",
     ["Ikki spiral", "Bir zanjir", "Uch burchak", "Kvadrat"],
     ["Двойная спираль", "Одна цепь", "Треугольник", "Квадрат"], 0),
    ("biology", "medium", "Qon guruhlarini kim kashf etgan?",
     "Кто открыл группы крови?",
     ["Karl Landshteyner", "Lui Paster", "Gregor Mendel", "Charlz Darvin"],
     ["Карл Ландштейнер", "Луи Пастер", "Грегор Мендель", "Чарльз Дарвин"], 0),
    ("biology", "hard", "Genetik kodning asosiy birligi nima deyiladi?",
     "Как называется основная единица генетического кода?",
     ["Kodon", "Geylon", "Proton", "Ferment"],
     ["Кодон", "Гейлон", "Протон", "Фермент"], 0),
    ("biology", "hard", "Tabiiy tanlanish nazariyasi muallifi kim?",
     "Кто автор теории естественного отбора?",
     ["Charlz Darvin", "Gregor Mendel", "Lui Paster", "Karl Linney"],
     ["Чарльз Дарвин", "Грегор Мендель", "Луи Пастер", "Карл Линней"], 0),

    ("math", "easy", "5 ning kvadrati nechaga teng?",
     "Чему равен квадрат числа 5?",
     ["25", "10", "15", "20"], ["25", "10", "15", "20"], 0),
    ("math", "easy", "To'g'ri to'rtburchakning burchaklari yig'indisi nechaga teng?",
     "Чему равна сумма углов прямоугольника?",
     ["360°", "180°", "90°", "270°"], ["360°", "180°", "90°", "270°"], 0),
    ("math", "medium", "Pifagor teoremasiga ko'ra to'g'ri burchakli uchburchakda: c² = ?",
     "По теореме Пифагора в прямоугольном треугольнике: c² = ?",
     ["a² + b²", "a² - b²", "a·b", "2a+2b"], ["a² + b²", "a² - b²", "a·b", "2a+2b"], 0),
    ("math", "medium", "π (Pi) sonining taxminiy qiymati?",
     "Приблизительное значение числа π (Пи)?",
     ["3.14", "2.71", "1.61", "4.13"], ["3,14", "2,71", "1,61", "4,13"], 0),
    ("math", "hard", "Kvadrat tenglama x²-5x+6=0 ning ildizlari?",
     "Корни квадратного уравнения x²-5x+6=0?",
     ["2 va 3", "1 va 6", "-2 va -3", "0 va 5"], ["2 и 3", "1 и 6", "-2 и -3", "0 и 5"], 0),
    ("math", "hard", "Hosila tushunchasi qaysi bo'limga tegishli?",
     "К какому разделу относится понятие производной?",
     ["Matematik analiz", "Geometriya", "Algebra", "Statistika"],
     ["Математический анализ", "Геометрия", "Алгебра", "Статистика"], 0),

    ("astronomy", "easy", "Quyosh sistemasidagi eng katta sayyora qaysi?",
     "Какая планета самая большая в Солнечной системе?",
     ["Yupiter", "Saturn", "Yer", "Mars"], ["Юпитер", "Сатурн", "Земля", "Марс"], 0),
    ("astronomy", "easy", "Yerga eng yaqin yulduz qaysi?",
     "Какая звезда ближе всего к Земле?",
     ["Quyosh", "Sirius", "Proksima Kentavr", "Vega"],
     ["Солнце", "Сириус", "Проксима Центавра", "Вега"], 0),
    ("astronomy", "medium", "Bir yorug'lik yili qanday o'lchov birligi?",
     "Какая это единица измерения — световой год?",
     ["Masofa", "Vaqt", "Tezlik", "Massa"], ["Расстояние", "Время", "Скорость", "Масса"], 0),
    ("astronomy", "medium", "Quyosh sistemasidagi eng issiq sayyora qaysi?",
     "Какая планета самая горячая в Солнечной системе?",
     ["Venera", "Merkuriy", "Mars", "Yupiter"], ["Венера", "Меркурий", "Марс", "Юпитер"], 0),
    ("astronomy", "hard", "Qora tuynuk (black hole) tushunchasi qaysi nazariyaga asoslanadi?",
     "На какой теории основано понятие чёрной дыры?",
     ["Umumiy nisbiylik nazariyasi", "Kvant mexanikasi", "Klassik mexanika", "Termodinamika"],
     ["Общая теория относительности", "Квантовая механика", "Классическая механика", "Термодинамика"], 0),
    ("astronomy", "hard", "Katta portlash (Big Bang) nazariyasi nimani tushuntiradi?",
     "Что объясняет теория Большого взрыва?",
     ["Koinotning kelib chiqishini", "Sayyoralar harakatini", "Quyosh dog'larini", "Meteoritlar tushishini"],
     ["Происхождение Вселенной", "Движение планет", "Солнечные пятна", "Падение метеоритов"], 0),

    ("geography", "easy", "Dunyodagi eng katta okean qaysi?",
     "Какой самый большой океан в мире?",
     ["Tinch okeani", "Atlantika okeani", "Hind okeani", "Shimoliy Muz okeani"],
     ["Тихий океан", "Атлантический океан", "Индийский океан", "Северный Ледовитый океан"], 0),
    ("geography", "easy", "Dunyodagi eng uzun daryo qaysi?",
     "Какая река самая длинная в мире?",
     ["Nil", "Amazonka", "Yangtszi", "Missisipi"], ["Нил", "Амазонка", "Янцзы", "Миссисипи"], 0),
    ("geography", "medium", "O'zbekiston poytaxti qaysi shahar?",
     "Какой город является столицей Узбекистана?",
     ["Toshkent", "Samarqand", "Buxoro", "Andijon"], ["Ташкент", "Самарканд", "Бухара", "Андижан"], 0),
    ("geography", "medium", "Dunyodagi eng baland tog' cho'qqisi?",
     "Самая высокая горная вершина в мире?",
     ["Everest", "K2", "Kilimanjaro", "Elbrus"], ["Эверест", "К2", "Килиманджаро", "Эльбрус"], 0),
    ("geography", "hard", "Qaysi kontinent eng issiq hisoblanadi?",
     "Какой континент считается самым жарким?",
     ["Afrika", "Osiyo", "Avstraliya", "Janubiy Amerika"], ["Африка", "Азия", "Австралия", "Южная Америка"], 0),
    ("geography", "hard", "Dunyodagi eng chuqur ko'l qaysi?",
     "Какое озеро самое глубокое в мире?",
     ["Baykal", "Kaspiy dengizi", "Viktoriya", "Tanganika"], ["Байкал", "Каспийское море", "Виктория", "Танганьика"], 0),
]

# ============================================================
# DATABASE
# ============================================================
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                lang TEXT DEFAULT 'uz',
                is_banned INTEGER DEFAULT 0,
                rating INTEGER DEFAULT 1000,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                matches_played INTEGER DEFAULT 0,
                referred_by INTEGER,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY,
                code TEXT UNIQUE
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT,
                difficulty TEXT,
                q_uz TEXT,
                q_ru TEXT,
                opt_uz TEXT,
                opt_ru TEXT,
                correct INTEGER,
                added_by INTEGER,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS solo_records (
                user_id INTEGER,
                subject_code TEXT,
                best_score INTEGER,
                best_time REAL,
                attempts INTEGER DEFAULT 0,
                updated_at TEXT,
                PRIMARY KEY (user_id, subject_code)
            );

            CREATE TABLE IF NOT EXISTS match_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_type TEXT,
                subject_code TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS match_participants (
                match_id INTEGER,
                user_id INTEGER,
                score INTEGER,
                correct_count INTEGER,
                total_time REAL,
                place INTEGER
            );

            CREATE TABLE IF NOT EXISTS achievements (
                user_id INTEGER,
                code TEXT,
                earned_at TEXT,
                PRIMARY KEY (user_id, code)
            );

            CREATE TABLE IF NOT EXISTS contact_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                message TEXT,
                created_at TEXT,
                answered INTEGER DEFAULT 0
            );
            """
        )
        await db.commit()

        cur = await db.execute("SELECT COUNT(*) FROM questions")
        (count,) = await cur.fetchone()
        if count == 0:
            now = datetime.utcnow().isoformat()
            for (subj, diff, q_uz, q_ru, opt_uz, opt_ru, correct) in SEED_QUESTIONS:
                await db.execute(
                    "INSERT INTO questions (subject_code, difficulty, q_uz, q_ru, opt_uz, opt_ru, correct, added_by, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (subj, diff, q_uz, q_ru, json.dumps(opt_uz, ensure_ascii=False),
                     json.dumps(opt_ru, ensure_ascii=False), correct, 0, now),
                )
            await db.commit()
            log.info("Seed savollar bazaga qo'shildi: %d ta", len(SEED_QUESTIONS))


async def get_or_create_user(user_id: int, username: str, full_name: str, referred_by: int = None):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        if row:
            return await _row_to_user(row)
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO users (user_id, username, full_name, lang, referred_by, created_at) VALUES (?,?,?,?,?,?)",
            (user_id, username, full_name, "uz", referred_by, now),
        )
        await db.commit()
        if referred_by:
            await db.execute("UPDATE users SET rating = rating + 10 WHERE user_id=?", (referred_by,))
            await db.commit()
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return await _row_to_user(row)


async def _row_to_user(row):
    cols = ["user_id", "username", "full_name", "lang", "is_banned", "rating",
            "wins", "losses", "matches_played", "referred_by", "created_at"]
    return dict(zip(cols, row))


async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return await _row_to_user(row) if row else None


async def set_user_lang(user_id: int, lang: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET lang=? WHERE user_id=?", (lang, user_id))
        await db.commit()


async def set_ban(user_id: int, banned: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_banned=? WHERE user_id=?", (1 if banned else 0, user_id))
        await db.commit()


async def get_questions(subject_code: str, difficulty: str, limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        if difficulty == "mixed":
            cur = await db.execute("SELECT * FROM questions WHERE subject_code=?", (subject_code,))
        else:
            cur = await db.execute(
                "SELECT * FROM questions WHERE subject_code=? AND difficulty=?", (subject_code, difficulty)
            )
        rows = await cur.fetchall()
        random.shuffle(rows)
        return rows[:limit]


async def add_question(subject_code, difficulty, q_uz, q_ru, opt_uz, opt_ru, correct, added_by):
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.utcnow().isoformat()
        await db.execute(
            "INSERT INTO questions (subject_code, difficulty, q_uz, q_ru, opt_uz, opt_ru, correct, added_by, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (subject_code, difficulty, q_uz, q_ru, json.dumps(opt_uz, ensure_ascii=False),
             json.dumps(opt_ru, ensure_ascii=False), correct, added_by, now),
        )
        await db.commit()


async def list_questions(limit=30):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id, subject_code, difficulty, q_uz FROM questions ORDER BY id DESC LIMIT ?", (limit,))
        return await cur.fetchall()


async def delete_question(qid: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM questions WHERE id=?", (qid,))
        await db.commit()


async def get_solo_record(user_id: int, subject_code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT best_score, best_time, attempts FROM solo_records WHERE user_id=? AND subject_code=?",
            (user_id, subject_code),
        )
        return await cur.fetchone()


async def update_solo_record(user_id: int, subject_code: str, score: int, total_time: float):
    async with aiosqlite.connect(DB_PATH) as db:
        rec = await get_solo_record(user_id, subject_code)
        now = datetime.utcnow().isoformat()
        if rec is None:
            await db.execute(
                "INSERT INTO solo_records (user_id, subject_code, best_score, best_time, attempts, updated_at) "
                "VALUES (?,?,?,?,1,?)",
                (user_id, subject_code, score, total_time, now),
            )
            await db.commit()
            return True
        best_score, best_time, attempts = rec
        is_better = score > best_score or (score == best_score and total_time < best_time)
        if is_better:
            await db.execute(
                "UPDATE solo_records SET best_score=?, best_time=?, attempts=attempts+1, updated_at=? "
                "WHERE user_id=? AND subject_code=?",
                (score, total_time, now, user_id, subject_code),
            )
        else:
            await db.execute(
                "UPDATE solo_records SET attempts=attempts+1, updated_at=? WHERE user_id=? AND subject_code=?",
                (now, user_id, subject_code),
            )
        await db.commit()
        return is_better


async def get_all_solo_records(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT subject_code, best_score, best_time FROM solo_records WHERE user_id=?", (user_id,)
        )
        return await cur.fetchall()


async def save_match_result(match_type: str, subject_code: str, results: list):
    """results: list of dict(user_id, score, correct_count, total_time, place)"""
    async with aiosqlite.connect(DB_PATH) as db:
        now = datetime.utcnow().isoformat()
        cur = await db.execute(
            "INSERT INTO match_history (match_type, subject_code, created_at) VALUES (?,?,?)",
            (match_type, subject_code, now),
        )
        match_id = cur.lastrowid
        for r in results:
            await db.execute(
                "INSERT INTO match_participants (match_id, user_id, score, correct_count, total_time, place) "
                "VALUES (?,?,?,?,?,?)",
                (match_id, r["user_id"], r["score"], r["correct_count"], r["total_time"], r["place"]),
            )
        await db.commit()
        return match_id


async def update_user_rating(user_id: int, delta: int, won: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT rating FROM users WHERE user_id=?", (user_id,))
        (rating,) = await cur.fetchone()
        new_rating = max(0, rating + delta)
        if won:
            await db.execute(
                "UPDATE users SET rating=?, wins=wins+1, matches_played=matches_played+1 WHERE user_id=?",
                (new_rating, user_id),
            )
        else:
            await db.execute(
                "UPDATE users SET rating=?, losses=losses+1, matches_played=matches_played+1 WHERE user_id=?",
                (new_rating, user_id),
            )
        await db.commit()
        return rating, new_rating


async def get_top_rating(limit=10):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT user_id, full_name, rating FROM users WHERE is_banned=0 ORDER BY rating DESC LIMIT ?", (limit,)
        )
        return await cur.fetchall()


async def award_achievement(user_id: int, code: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(
                "INSERT INTO achievements (user_id, code, earned_at) VALUES (?,?,?)",
                (user_id, code, datetime.utcnow().isoformat()),
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def get_achievements(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT code FROM achievements WHERE user_id=?", (user_id,))
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def get_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        (users,) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM questions")
        (questions,) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM match_history")
        (matches,) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned=1")
        (banned,) = await cur.fetchone()
        return users, questions, matches, banned


async def get_all_user_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users")
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def save_contact_message(user_id: int, message: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO contact_messages (user_id, message, created_at) VALUES (?,?,?)",
            (user_id, message, datetime.utcnow().isoformat()),
        )
        await db.commit()


# ============================================================
# IN-MEMORY MATCH ENGINE (duel / multiplayer)
# ============================================================
class Match:
    """Duel yoki multiplayer o'yin holatini xotirada saqlaydi."""

    _id_counter = 1

    def __init__(self, match_type: str, host_id: int, subject_code: str, difficulty: str):
        self.id = Match._id_counter
        Match._id_counter += 1
        self.match_type = match_type  # 'duel' yoki 'multi'
        self.host_id = host_id
        self.subject_code = subject_code
        self.difficulty = difficulty
        self.participants = {host_id: {"score": 0, "correct": 0, "total_time": 0.0, "name": ""}}
        self.status = "waiting"  # waiting -> running -> finished
        self.questions = []
        self.q_index = -1
        self.q_sent_at = 0.0
        self.answers_this_q = {}  # user_id -> bool answered
        self.lock = asyncio.Lock()
        self.timeout_task = None

    def is_full_enough(self):
        need = 2
        return len(self.participants) >= need


active_matches: dict[int, Match] = {}


def get_match(match_id: int):
    return active_matches.get(match_id)


# ============================================================
# FSM STATES
# ============================================================
class Onboarding(StatesGroup):
    choosing_lang = State()


class SoloFlow(StatesGroup):
    choosing_subject = State()
    choosing_difficulty = State()
    in_quiz = State()


class DuelFlow(StatesGroup):
    choosing_subject = State()
    choosing_difficulty = State()


class MultiFlow(StatesGroup):
    choosing_subject = State()
    choosing_difficulty = State()


class ContactAdmin(StatesGroup):
    waiting_message = State()


class AdminReply(StatesGroup):
    waiting_text = State()


class AdminBroadcast(StatesGroup):
    waiting_text = State()


class AdminAddQuestion(StatesGroup):
    choosing_subject = State()
    choosing_difficulty = State()
    q_uz = State()
    q_ru = State()
    opt_uz_1 = State()
    opt_uz_2 = State()
    opt_uz_3 = State()
    opt_uz_4 = State()
    opt_ru_1 = State()
    opt_ru_2 = State()
    opt_ru_3 = State()
    opt_ru_4 = State()
    choosing_correct = State()


class AdminBan(StatesGroup):
    waiting_id = State()


# ============================================================
# KEYBOARDS
# ============================================================
def kb_lang() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🇺🇿 O'zbekcha", callback_data="lang:uz")
    b.button(text="🇷🇺 Русский", callback_data="lang:ru")
    b.adjust(2)
    return b.as_markup()


def kb_main_menu(lang: str, is_admin: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "btn_solo"), callback_data="menu:solo")
    b.button(text=t(lang, "btn_duel"), callback_data="menu:duel")
    b.button(text=t(lang, "btn_multi"), callback_data="menu:multi")
    b.button(text=t(lang, "btn_rating"), callback_data="menu:rating")
    b.button(text=t(lang, "btn_profile"), callback_data="menu:profile")
    b.button(text=t(lang, "btn_lang"), callback_data="menu:lang")
    b.button(text=t(lang, "btn_help"), callback_data="menu:help")
    if is_admin:
        b.button(text=t(lang, "btn_admin"), callback_data="menu:admin")
    b.adjust(2, 2, 2, 1, 1)
    return b.as_markup()


def kb_subjects(lang: str, prefix: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for code, names in SUBJECT_NAMES.items():
        b.button(text=names[lang], callback_data=f"{prefix}:{code}")
    b.button(text=t(lang, "back"), callback_data="menu:back")
    b.adjust(2)
    return b.as_markup()


def kb_difficulty(lang: str, prefix: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for d in ["easy", "medium", "hard", "mixed"]:
        b.button(text=t(lang, DIFF_KEY[d]), callback_data=f"{prefix}:{d}")
    b.button(text=t(lang, "back"), callback_data="menu:back")
    b.adjust(2, 2, 1)
    return b.as_markup()


def kb_question(lang: str, options: list, mode: str, extra: str = "") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i, opt in enumerate(options):
        b.button(text=opt, callback_data=f"ans:{mode}:{extra}:{i}")
    b.adjust(1)
    return b.as_markup()


def kb_match_waiting(lang: str, match_id: int, is_host: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if is_host:
        b.button(text=t(lang, "btn_start_match"), callback_data=f"matchstart:{match_id}")
    b.adjust(1)
    return b.as_markup()


def kb_back(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "back"), callback_data="menu:back")
    return b.as_markup()


def kb_cancel(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "cancel"), callback_data="cancel:fsm")
    return b.as_markup()


def kb_admin_menu(lang: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t(lang, "admin_stats_btn"), callback_data="admin:stats")
    b.button(text=t(lang, "admin_broadcast_btn"), callback_data="admin:broadcast")
    b.button(text=t(lang, "admin_addq_btn"), callback_data="admin:addq")
    b.button(text=t(lang, "admin_listq_btn"), callback_data="admin:listq")
    b.button(text=t(lang, "admin_ban_btn"), callback_data="admin:ban")
    b.button(text=t(lang, "back"), callback_data="menu:back")
    b.adjust(2, 2, 1, 1)
    return b.as_markup()


def kb_correct_choice(lang: str, opts: list) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i, o in enumerate(opts):
        b.button(text=f"{i+1}. {o}", callback_data=f"addqcorrect:{i}")
    b.adjust(1)
    return b.as_markup()


# ============================================================
# ROUTER & BOT INIT
# ============================================================
router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def safe_edit(cb: CallbackQuery, text: str, kb: InlineKeyboardMarkup = None):
    try:
        await cb.message.edit_text(text, reply_markup=kb)
    except Exception:
        await cb.message.answer(text, reply_markup=kb)


# ------------------------------------------------------------
# /start, til tanlash, asosiy menyu
# ------------------------------------------------------------
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, command: CommandObject):
    await state.clear()
    payload = command.args

    referred_by = None
    join_match_id = None
    if payload:
        if payload.startswith("ref_"):
            try:
                referred_by = int(payload.split("_", 1)[1])
                if referred_by == message.from_user.id:
                    referred_by = None
            except ValueError:
                pass
        elif payload.startswith("join_"):
            try:
                join_match_id = int(payload.split("_", 1)[1])
            except ValueError:
                pass

    existing = await get_user(message.from_user.id)
    user = await get_or_create_user(
        message.from_user.id,
        message.from_user.username or "",
        message.from_user.full_name,
        referred_by if not existing else None,
    )

    if user["is_banned"]:
        await message.answer(t(user["lang"], "banned"))
        return

    if join_match_id is not None:
        await try_join_match(message, user, join_match_id)
        return

    if not existing:
        await message.answer(t("uz", "welcome"), reply_markup=kb_lang())
        await state.set_state(Onboarding.choosing_lang)
    else:
        await message.answer(
            t(user["lang"], "main_menu"), reply_markup=kb_main_menu(user["lang"], is_admin(message.from_user.id))
        )


@router.callback_query(F.data.startswith("lang:"), Onboarding.choosing_lang)
async def cb_choose_lang_onboarding(cb: CallbackQuery, state: FSMContext):
    lang = cb.data.split(":")[1]
    await set_user_lang(cb.from_user.id, lang)
    await state.clear()
    await safe_edit(cb, t(lang, "lang_set"))
    await cb.message.answer(
        t(lang, "main_menu"), reply_markup=kb_main_menu(lang, is_admin(cb.from_user.id))
    )
    await cb.answer()


@router.callback_query(F.data == "menu:lang")
async def cb_menu_lang(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    await state.set_state(Onboarding.choosing_lang)
    await safe_edit(cb, t(user["lang"], "welcome"), kb_lang())
    await cb.answer()


@router.callback_query(F.data.startswith("lang:"))
async def cb_choose_lang_anytime(cb: CallbackQuery, state: FSMContext):
    lang = cb.data.split(":")[1]
    await set_user_lang(cb.from_user.id, lang)
    await state.clear()
    await safe_edit(cb, t(lang, "lang_set"))
    await cb.message.answer(
        t(lang, "main_menu"), reply_markup=kb_main_menu(lang, is_admin(cb.from_user.id))
    )
    await cb.answer()


@router.callback_query(F.data == "menu:back")
async def cb_menu_back(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    user = await get_user(cb.from_user.id)
    await safe_edit(cb, t(user["lang"], "main_menu"), kb_main_menu(user["lang"], is_admin(cb.from_user.id)))
    await cb.answer()


@router.callback_query(F.data == "cancel:fsm")
async def cb_cancel_fsm(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    user = await get_user(cb.from_user.id)
    await safe_edit(cb, t(user["lang"], "cancelled"))
    await cb.message.answer(t(user["lang"], "main_menu"), reply_markup=kb_main_menu(user["lang"], is_admin(cb.from_user.id)))
    await cb.answer()


# ------------------------------------------------------------
# SOLO REJIM
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:solo")
async def cb_menu_solo(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    await state.set_state(SoloFlow.choosing_subject)
    await safe_edit(cb, t(user["lang"], "choose_subject"), kb_subjects(user["lang"], "solosubj"))
    await cb.answer()


@router.callback_query(F.data.startswith("solosubj:"), SoloFlow.choosing_subject)
async def cb_solo_subject(cb: CallbackQuery, state: FSMContext):
    subject = cb.data.split(":")[1]
    await state.update_data(subject=subject)
    user = await get_user(cb.from_user.id)
    await state.set_state(SoloFlow.choosing_difficulty)
    await safe_edit(cb, t(user["lang"], "choose_difficulty"), kb_difficulty(user["lang"], "solodiff"))
    await cb.answer()


@router.callback_query(F.data.startswith("solodiff:"), SoloFlow.choosing_difficulty)
async def cb_solo_difficulty(cb: CallbackQuery, state: FSMContext):
    difficulty = cb.data.split(":")[1]
    data = await state.update_data(difficulty=difficulty)
    user = await get_user(cb.from_user.id)
    subject = data["subject"]

    qs = await get_questions(subject, difficulty, QUESTIONS_PER_ROUND)
    if not qs:
        await safe_edit(cb, t(user["lang"], "no_questions"), kb_back(user["lang"]))
        await cb.answer()
        return

    rec = await get_solo_record(cb.from_user.id, subject)
    best_score, best_time = (rec[0], rec[1]) if rec else (0, 0.0)

    await state.update_data(
        questions=[list(q) for q in qs],
        q_idx=0,
        score=0,
        correct_count=0,
        total_time=0.0,
        start_ts=time.time(),
    )
    await state.set_state(SoloFlow.in_quiz)

    subj_name = SUBJECT_NAMES[subject][user["lang"]]
    await safe_edit(
        cb,
        t(user["lang"], "solo_start", subject=subj_name, score=best_score, time=round(best_time, 1)),
    )
    await send_solo_question(cb.message, state, user["lang"])
    await cb.answer()


async def send_solo_question(message: Message, state: FSMContext, lang: str):
    data = await state.get_data()
    qs = data["questions"]
    idx = data["q_idx"]
    q = qs[idx]
    # q columns: id, subject_code, difficulty, q_uz, q_ru, opt_uz, opt_ru, correct, added_by, created_at
    q_text = q[3] if lang == "uz" else q[4]
    options = json.loads(q[5] if lang == "uz" else q[6])

    header = t(lang, "question_header", cur=idx + 1, total=len(qs), left=SOLO_TIMEOUT)
    await message.answer(f"{header}\n\n<b>{q_text}</b>", reply_markup=kb_question(lang, options, "solo"))
    await state.update_data(q_sent_at=time.time())


@router.callback_query(F.data.startswith("ans:solo:"), SoloFlow.in_quiz)
async def cb_solo_answer(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    data = await state.get_data()
    qs = data["questions"]
    idx = data["q_idx"]
    q = qs[idx]
    correct_idx = q[7]
    chosen = int(cb.data.split(":")[-1])
    elapsed = time.time() - data["q_sent_at"]
    elapsed = min(elapsed, SOLO_TIMEOUT)

    options = json.loads(q[5] if user["lang"] == "uz" else q[6])
    is_correct = chosen == correct_idx
    score = data["score"]
    correct_count = data["correct_count"]
    if is_correct:
        bonus = max(0, round((SOLO_TIMEOUT - elapsed) * 2))
        score += 100 + bonus
        correct_count += 1
        feedback = t(user["lang"], "correct")
    else:
        feedback = t(user["lang"], "wrong", answer=options[correct_idx])

    total_time = data["total_time"] + elapsed

    try:
        await cb.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await cb.message.answer(feedback)

    idx += 1
    await state.update_data(score=score, correct_count=correct_count, total_time=total_time, q_idx=idx)

    if idx >= len(qs):
        await finish_solo(cb.message, state, user)
    else:
        await send_solo_question(cb.message, state, user["lang"])
    await cb.answer()


async def finish_solo(message: Message, state: FSMContext, user: dict):
    data = await state.get_data()
    lang = user["lang"]
    subject = data["subject"]
    score = data["score"]
    correct_count = data["correct_count"]
    total = len(data["questions"])
    total_time = round(data["total_time"], 1)

    is_new_record = await update_solo_record(user["user_id"], subject, score, total_time)
    record_msg = t(lang, "new_record") if is_new_record else t(lang, "no_new_record", score=score)

    await message.answer(
        t(lang, "solo_result", score=score, correct=correct_count, total=total, time=total_time, record_msg=record_msg)
    )

    first = await award_achievement(user["user_id"], "first_solo")
    if first:
        await notify_achievement(message, lang, "first_solo")
    if correct_count == total:
        got = await award_achievement(user["user_id"], "perfect_solo")
        if got:
            await notify_achievement(message, lang, "perfect_solo")

    await state.clear()
    await message.answer(t(lang, "main_menu"), reply_markup=kb_main_menu(lang, is_admin(user["user_id"])))


async def notify_achievement(message: Message, lang: str, code: str):
    name = ACHIEVEMENTS[code][lang]
    await message.answer(f"🏅 {name}")


# ------------------------------------------------------------
# DUEL (1v1) va MULTI (ko'p kishilik) — lobbi yaratish
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:duel")
async def cb_menu_duel(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    await state.set_state(DuelFlow.choosing_subject)
    await safe_edit(cb, t(user["lang"], "choose_subject"), kb_subjects(user["lang"], "duelsubj"))
    await cb.answer()


@router.callback_query(F.data == "menu:multi")
async def cb_menu_multi(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    await state.set_state(MultiFlow.choosing_subject)
    await safe_edit(cb, t(user["lang"], "choose_subject"), kb_subjects(user["lang"], "multisubj"))
    await cb.answer()


@router.callback_query(F.data.startswith("duelsubj:"), DuelFlow.choosing_subject)
async def cb_duel_subject(cb: CallbackQuery, state: FSMContext):
    subject = cb.data.split(":")[1]
    await state.update_data(subject=subject)
    user = await get_user(cb.from_user.id)
    await state.set_state(DuelFlow.choosing_difficulty)
    await safe_edit(cb, t(user["lang"], "choose_difficulty"), kb_difficulty(user["lang"], "dueldiff"))
    await cb.answer()


@router.callback_query(F.data.startswith("multisubj:"), MultiFlow.choosing_subject)
async def cb_multi_subject(cb: CallbackQuery, state: FSMContext):
    subject = cb.data.split(":")[1]
    await state.update_data(subject=subject)
    user = await get_user(cb.from_user.id)
    await state.set_state(MultiFlow.choosing_difficulty)
    await safe_edit(cb, t(user["lang"], "choose_difficulty"), kb_difficulty(user["lang"], "multidiff"))
    await cb.answer()


@router.callback_query(F.data.startswith("dueldiff:"), DuelFlow.choosing_difficulty)
async def cb_duel_difficulty(cb: CallbackQuery, state: FSMContext):
    difficulty = cb.data.split(":")[1]
    data = await state.get_data()
    subject = data["subject"]
    user = await get_user(cb.from_user.id)

    qs = await get_questions(subject, difficulty, QUESTIONS_PER_ROUND)
    if not qs:
        await safe_edit(cb, t(user["lang"], "no_questions"), kb_back(user["lang"]))
        await cb.answer()
        return

    match = Match("duel", cb.from_user.id, subject, difficulty)
    match.participants[cb.from_user.id]["name"] = user["full_name"]
    active_matches[match.id] = match
    await state.clear()

    me = await cb.bot.get_me()
    link = f"https://t.me/{me.username}?start=join_{match.id}"
    subj_name = SUBJECT_NAMES[subject][user["lang"]]
    await safe_edit(
        cb,
        t(user["lang"], "duel_created", subject=subj_name, link=link, count=len(match.participants)),
        kb_match_waiting(user["lang"], match.id, True),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("multidiff:"), MultiFlow.choosing_difficulty)
async def cb_multi_difficulty(cb: CallbackQuery, state: FSMContext):
    difficulty = cb.data.split(":")[1]
    data = await state.get_data()
    subject = data["subject"]
    user = await get_user(cb.from_user.id)

    qs = await get_questions(subject, difficulty, QUESTIONS_PER_ROUND)
    if not qs:
        await safe_edit(cb, t(user["lang"], "no_questions"), kb_back(user["lang"]))
        await cb.answer()
        return

    match = Match("multi", cb.from_user.id, subject, difficulty)
    match.participants[cb.from_user.id]["name"] = user["full_name"]
    active_matches[match.id] = match
    await state.clear()

    me = await cb.bot.get_me()
    link = f"https://t.me/{me.username}?start=join_{match.id}"
    subj_name = SUBJECT_NAMES[subject][user["lang"]]
    players = ", ".join(p["name"] for p in match.participants.values())
    await safe_edit(
        cb,
        t(user["lang"], "multi_created", subject=subj_name, link=link, count=len(match.participants), players=players),
        kb_match_waiting(user["lang"], match.id, True),
    )
    await cb.answer()


async def try_join_match(message: Message, user: dict, match_id: int):
    lang = user["lang"]
    match = get_match(match_id)
    if not match or match.status != "waiting":
        await message.answer(t(lang, "match_full_or_gone"))
        await message.answer(t(lang, "main_menu"), reply_markup=kb_main_menu(lang, is_admin(user["user_id"])))
        return
    if user["user_id"] in match.participants:
        await message.answer(t(lang, "already_in_match"))
        return
    if match.match_type == "duel" and len(match.participants) >= 2:
        await message.answer(t(lang, "match_full_or_gone"))
        return

    match.participants[user["user_id"]] = {"score": 0, "correct": 0, "total_time": 0.0, "name": user["full_name"]}
    await message.answer(t(lang, "joined_match"))

    host = await get_user(match.host_id)
    subj_name = SUBJECT_NAMES[match.subject_code][host["lang"]]
    try:
        await message.bot.send_message(match.host_id, t(host["lang"], "opponent_joined", name=user["full_name"]))
    except Exception:
        pass

    if match.match_type == "duel":
        text = t(lang, "duel_created", subject=SUBJECT_NAMES[match.subject_code][lang],
                  link="", count=len(match.participants)).split("\n\n")[0]
        await message.answer(
            f"{text}\n\n{t(lang, 'match_not_enough') if len(match.participants) < 2 else ''}",
            reply_markup=kb_match_waiting(lang, match.id, False),
        )
        # avtomatik boshlash duelda ikkinchi kishi kirganda
        if len(match.participants) >= 2:
            await start_match(message.bot, match)
    else:
        players = ", ".join(p["name"] for p in match.participants.values())
        me = await message.bot.get_me()
        link = f"https://t.me/{me.username}?start=join_{match.id}"
        await message.answer(
            t(lang, "multi_created", subject=subj_name, link=link, count=len(match.participants), players=players),
            reply_markup=kb_match_waiting(lang, match.id, user["user_id"] == match.host_id),
        )


@router.callback_query(F.data.startswith("matchstart:"))
async def cb_match_start(cb: CallbackQuery):
    match_id = int(cb.data.split(":")[1])
    user = await get_user(cb.from_user.id)
    match = get_match(match_id)
    if not match or match.status != "waiting":
        await cb.answer(t(user["lang"], "match_full_or_gone"), show_alert=True)
        return
    if cb.from_user.id != match.host_id:
        await cb.answer(t(user["lang"], "only_host_can_start"), show_alert=True)
        return
    if not match.is_full_enough():
        await cb.answer(t(user["lang"], "match_not_enough"), show_alert=True)
        return
    await cb.answer()
    await start_match(cb.bot, match)


async def start_match(bot: Bot, match: Match):
    if match.status != "waiting":
        return
    match.status = "running"
    qs = await get_questions(match.subject_code, match.difficulty, QUESTIONS_PER_ROUND)
    match.questions = [list(q) for q in qs]

    for uid in match.participants:
        u = await get_user(uid)
        subj_name = SUBJECT_NAMES[match.subject_code][u["lang"]]
        try:
            await bot.send_message(uid, t(u["lang"], "match_starting", subject=subj_name))
        except Exception:
            pass

    await send_match_question(bot, match)


async def send_match_question(bot: Bot, match: Match):
    match.q_index += 1
    if match.q_index >= len(match.questions):
        await finish_match(bot, match)
        return

    match.answers_this_q = {}
    match.q_sent_at = time.time()
    q = match.questions[match.q_index]

    for uid in match.participants:
        u = await get_user(uid)
        lang = u["lang"]
        q_text = q[3] if lang == "uz" else q[4]
        options = json.loads(q[5] if lang == "uz" else q[6])
        header = t(lang, "question_header", cur=match.q_index + 1, total=len(match.questions), left=QUESTION_TIMEOUT)
        try:
            await bot.send_message(
                uid,
                f"{header}\n\n<b>{q_text}</b>",
                reply_markup=kb_question(lang, options, "match", extra=str(match.id)),
            )
        except Exception:
            pass

    if match.timeout_task:
        match.timeout_task.cancel()
    match.timeout_task = asyncio.create_task(_match_timeout_watch(bot, match, match.q_index))


async def _match_timeout_watch(bot: Bot, match: Match, q_index: int):
    try:
        await asyncio.sleep(QUESTION_TIMEOUT)
    except asyncio.CancelledError:
        return
    async with match.lock:
        if match.q_index != q_index or match.status != "running":
            return
        for uid in match.participants:
            if uid not in match.answers_this_q:
                u = await get_user(uid)
                try:
                    await bot.send_message(uid, t(u["lang"], "timeout"))
                except Exception:
                    pass
                match.answers_this_q[uid] = True
        await send_match_question(bot, match)


@router.callback_query(F.data.startswith("ans:match:"))
async def cb_match_answer(cb: CallbackQuery):
    parts = cb.data.split(":")
    match_id = int(parts[2])
    chosen = int(parts[3])
    match = get_match(match_id)
    user = await get_user(cb.from_user.id)
    lang = user["lang"]

    if not match or match.status != "running" or cb.from_user.id not in match.participants:
        await cb.answer()
        return

    async with match.lock:
        if cb.from_user.id in match.answers_this_q:
            await cb.answer()
            return
        q = match.questions[match.q_index]
        correct_idx = q[7]
        options = json.loads(q[5] if lang == "uz" else q[6])
        elapsed = min(time.time() - match.q_sent_at, QUESTION_TIMEOUT)
        is_correct = chosen == correct_idx

        p = match.participants[cb.from_user.id]
        if is_correct:
            bonus = max(0, round((QUESTION_TIMEOUT - elapsed) * 3))
            p["score"] += 100 + bonus
            p["correct"] += 1
            feedback = t(lang, "correct")
        else:
            feedback = t(lang, "wrong", answer=options[correct_idx])
        p["total_time"] += elapsed
        match.answers_this_q[cb.from_user.id] = True

        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await cb.message.answer(feedback)
        await cb.answer()

        all_answered = all(uid in match.answers_this_q for uid in match.participants)
        if all_answered:
            if match.timeout_task:
                match.timeout_task.cancel()
            await send_match_question(cb.bot, match)
        else:
            await cb.message.answer(t(lang, "waiting_others"))


async def finish_match(bot: Bot, match: Match):
    match.status = "finished"
    ranking = sorted(match.participants.items(), key=lambda kv: (-kv[1]["score"], kv[1]["total_time"]))

    results = []
    for place, (uid, p) in enumerate(ranking, start=1):
        results.append({
            "user_id": uid, "score": p["score"], "correct_count": p["correct"],
            "total_time": round(p["total_time"], 1), "place": place,
        })
    await save_match_result(match.match_type, match.subject_code, results)

    n = len(ranking)
    for place, (uid, p) in enumerate(ranking, start=1):
        won = place == 1
        if n == 2:
            delta = 25 if won else -15
        else:
            delta = max(5, 30 - (place - 1) * 10) if won or place <= 3 else -10
        old_rating, new_rating = await update_user_rating(uid, delta, won)

        u = await get_user(uid)
        lang = u["lang"]
        text = t(lang, "match_finished_title")
        for pl, (uid2, p2) in enumerate(ranking, start=1):
            medal = MEDALS[pl - 1] if pl <= 3 else "🔹"
            uu = await get_user(uid2)
            text += t(lang, "place_line", medal=medal, place=pl, name=uu["full_name"],
                      score=p2["score"], correct=p2["correct"], total=len(match.questions))
        sign = "+" if new_rating >= old_rating else ""
        text += t(lang, "rating_change", old=old_rating, new=new_rating, delta=f"{sign}{new_rating - old_rating}")
        try:
            await bot.send_message(uid, text)
            await bot.send_message(uid, t(lang, "main_menu"), reply_markup=kb_main_menu(lang, is_admin(uid)))
        except Exception:
            pass

        if won:
            got = await award_achievement(uid, "first_duel_win")
            if got:
                await notify_achievement_direct(bot, uid, lang, "first_duel_win")
            if match.match_type == "multi":
                got = await award_achievement(uid, "multiplayer_champion")
                if got:
                    await notify_achievement_direct(bot, uid, lang, "multiplayer_champion")
            uu = await get_user(uid)
            for wcount, code in [(5, "wins_5"), (10, "wins_10"), (25, "wins_25")]:
                if uu["wins"] >= wcount:
                    got = await award_achievement(uid, code)
                    if got:
                        await notify_achievement_direct(bot, uid, lang, code)

    del active_matches[match.id]


async def notify_achievement_direct(bot: Bot, user_id: int, lang: str, code: str):
    name = ACHIEVEMENTS[code][lang]
    try:
        await bot.send_message(user_id, f"🏅 {name}")
    except Exception:
        pass


# ------------------------------------------------------------
# REYTING
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:rating")
async def cb_menu_rating(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["lang"]
    top = await get_top_rating(10)
    text = t(lang, "rating_title")
    for i, (uid, name, rating) in enumerate(top, start=1):
        medal = MEDALS[i - 1] if i <= 3 else "🔹"
        text += t(lang, "rating_line", medal=medal, place=i, name=name, rating=rating)
    await safe_edit(cb, text, kb_back(lang))
    await cb.answer()


# ------------------------------------------------------------
# PROFIL
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:profile")
async def cb_menu_profile(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["lang"]
    ach_codes = await get_achievements(user["user_id"])
    ach_text = ", ".join(ACHIEVEMENTS[c][lang] for c in ach_codes) if ach_codes else "—"

    me = await cb.bot.get_me()
    ref_link = f"https://t.me/{me.username}?start=ref_{user['user_id']}"

    text = t(lang, "profile_title") + t(
        lang, "profile_body",
        name=user["full_name"], rating=user["rating"], wins=user["wins"], losses=user["losses"],
        matches=user["matches_played"], achievements=ach_text, ref_link=ref_link,
    )

    records = await get_all_solo_records(user["user_id"])
    if records:
        text += t(lang, "solo_records_title")
        for subject_code, best_score, best_time in records:
            subj_name = SUBJECT_NAMES.get(subject_code, {}).get(lang, subject_code)
            text += f"• {subj_name}: {best_score} ball ({round(best_time,1)}s)\n"
    else:
        text += t(lang, "solo_records_title") + t(lang, "no_records")

    await safe_edit(cb, text, kb_back(lang))
    await cb.answer()


# ------------------------------------------------------------
# ADMIN BILAN BOG'LANISH (yordam)
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:help")
async def cb_menu_help(cb: CallbackQuery, state: FSMContext):
    user = await get_user(cb.from_user.id)
    await state.set_state(ContactAdmin.waiting_message)
    await safe_edit(cb, t(user["lang"], "help_prompt"), kb_cancel(user["lang"]))
    await cb.answer()


@router.message(ContactAdmin.waiting_message)
async def msg_contact_admin(message: Message, state: FSMContext):
    user = await get_user(message.from_user.id)
    lang = user["lang"]
    await save_contact_message(message.from_user.id, message.text or "")
    await state.clear()
    await message.answer(t(lang, "help_sent"), reply_markup=kb_main_menu(lang, is_admin(message.from_user.id)))

    b = InlineKeyboardBuilder()
    b.button(text="✍️ Javob berish / Ответить", callback_data=f"adminreply:{message.from_user.id}")
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(
                admin_id,
                f"📩 <b>Yangi murojaat</b>\nFoydalanuvchi: {user['full_name']} (id: {message.from_user.id})\n\n{message.text}",
                reply_markup=b.as_markup(),
            )
        except Exception:
            pass


@router.callback_query(F.data.startswith("adminreply:"))
async def cb_admin_reply_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer(t("uz", "not_admin"), show_alert=True)
        return
    target_id = int(cb.data.split(":")[1])
    await state.set_state(AdminReply.waiting_text)
    await state.update_data(target_id=target_id)
    await cb.message.answer(t("uz", "admin_reply_prompt"))
    await cb.answer()


@router.message(AdminReply.waiting_text)
async def msg_admin_reply(message: Message, state: FSMContext):
    data = await state.get_data()
    target_id = data["target_id"]
    target = await get_user(target_id)
    if target:
        try:
            await message.bot.send_message(target_id, t(target["lang"], "user_got_reply", text=message.text))
        except Exception:
            pass
    await state.clear()
    await message.answer(t("uz", "admin_reply_sent"))


# ------------------------------------------------------------
# ADMIN PANEL
# ------------------------------------------------------------
@router.callback_query(F.data == "menu:admin")
async def cb_menu_admin(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer(t("uz", "not_admin"), show_alert=True)
        return
    user = await get_user(cb.from_user.id)
    await safe_edit(cb, t(user["lang"], "admin_menu"), kb_admin_menu(user["lang"]))
    await cb.answer()


@router.callback_query(F.data == "admin:stats")
async def cb_admin_stats(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        return
    user = await get_user(cb.from_user.id)
    users, questions, matches, banned = await get_stats()
    await safe_edit(
        cb,
        t(user["lang"], "admin_stats", users=users, questions=questions, matches=matches, banned=banned),
        kb_admin_menu(user["lang"]),
    )
    await cb.answer()


@router.callback_query(F.data == "admin:broadcast")
async def cb_admin_broadcast(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        return
    user = await get_user(cb.from_user.id)
    await state.set_state(AdminBroadcast.waiting_text)
    await safe_edit(cb, t(user["lang"], "broadcast_prompt"), kb_cancel(user["lang"]))
    await cb.answer()


@router.message(AdminBroadcast.waiting_text)
async def msg_admin_broadcast(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    user = await get_user(message.from_user.id)
    await state.clear()
    ids = await get_all_user_ids()
    count = 0
    for uid in ids:
        try:
            await message.bot.copy_message(uid, message.chat.id, message.message_id)
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            continue
    await message.answer(t(user["lang"], "broadcast_sent", count=count), reply_markup=kb_admin_menu(user["lang"]))


@router.callback_query(F.data == "admin:addq")
async def cb_admin_addq(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        return
    user = await get_user(cb.from_user.id)
    await state.set_state(AdminAddQuestion.choosing_subject)
    await safe_edit(cb, t(user["lang"], "addq_subject"), kb_subjects(user["lang"], "addqsubj"))
    await cb.answer()


@router.callback_query(F.data.startswith("addqsubj:"), AdminAddQuestion.choosing_subject)
async def cb_addq_subject(cb: CallbackQuery, state: FSMContext):
    subject = cb.data.split(":")[1]
    await state.update_data(subject=subject)
    user = await get_user(cb.from_user.id)
    await state.set_state(AdminAddQuestion.choosing_difficulty)
    b = InlineKeyboardBuilder()
    for d in ["easy", "medium", "hard"]:
        b.button(text=t(user["lang"], DIFF_KEY[d]), callback_data=f"addqdiff:{d}")
    b.adjust(3)
    await safe_edit(cb, t(user["lang"], "addq_difficulty"), b.as_markup())
    await cb.answer()


@router.callback_query(F.data.startswith("addqdiff:"), AdminAddQuestion.choosing_difficulty)
async def cb_addq_difficulty(cb: CallbackQuery, state: FSMContext):
    difficulty = cb.data.split(":")[1]
    await state.update_data(difficulty=difficulty)
    user = await get_user(cb.from_user.id)
    await state.set_state(AdminAddQuestion.q_uz)
    await safe_edit(cb, t(user["lang"], "addq_q_uz"), kb_cancel(user["lang"]))
    await cb.answer()


@router.message(AdminAddQuestion.q_uz)
async def msg_addq_q_uz(message: Message, state: FSMContext):
    await state.update_data(q_uz=message.text)
    user = await get_user(message.from_user.id)
    await state.set_state(AdminAddQuestion.q_ru)
    await message.answer(t(user["lang"], "addq_q_ru"), reply_markup=kb_cancel(user["lang"]))


@router.message(AdminAddQuestion.q_ru)
async def msg_addq_q_ru(message: Message, state: FSMContext):
    await state.update_data(q_ru=message.text)
    user = await get_user(message.from_user.id)
    await state.set_state(AdminAddQuestion.opt_uz_1)
    await message.answer(t(user["lang"], "addq_opt_uz", n=1), reply_markup=kb_cancel(user["lang"]))


async def _ask_next_option(message: Message, state: FSMContext, user, next_state, key_text, n):
    await state.set_state(next_state)
    await message.answer(t(user["lang"], key_text, n=n), reply_markup=kb_cancel(user["lang"]))


@router.message(AdminAddQuestion.opt_uz_1)
async def msg_opt_uz_1(message: Message, state: FSMContext):
    await state.update_data(opt_uz_1=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_uz_2, "addq_opt_uz", 2)


@router.message(AdminAddQuestion.opt_uz_2)
async def msg_opt_uz_2(message: Message, state: FSMContext):
    await state.update_data(opt_uz_2=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_uz_3, "addq_opt_uz", 3)


@router.message(AdminAddQuestion.opt_uz_3)
async def msg_opt_uz_3(message: Message, state: FSMContext):
    await state.update_data(opt_uz_3=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_uz_4, "addq_opt_uz", 4)


@router.message(AdminAddQuestion.opt_uz_4)
async def msg_opt_uz_4(message: Message, state: FSMContext):
    await state.update_data(opt_uz_4=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_ru_1, "addq_opt_ru", 1)


@router.message(AdminAddQuestion.opt_ru_1)
async def msg_opt_ru_1(message: Message, state: FSMContext):
    await state.update_data(opt_ru_1=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_ru_2, "addq_opt_ru", 2)


@router.message(AdminAddQuestion.opt_ru_2)
async def msg_opt_ru_2(message: Message, state: FSMContext):
    await state.update_data(opt_ru_2=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_ru_3, "addq_opt_ru", 3)


@router.message(AdminAddQuestion.opt_ru_3)
async def msg_opt_ru_3(message: Message, state: FSMContext):
    await state.update_data(opt_ru_3=message.text)
    user = await get_user(message.from_user.id)
    await _ask_next_option(message, state, user, AdminAddQuestion.opt_ru_4, "addq_opt_ru", 4)


@router.message(AdminAddQuestion.opt_ru_4)
async def msg_opt_ru_4(message: Message, state: FSMContext):
    data = await state.update_data(opt_ru_4=message.text)
    user = await get_user(message.from_user.id)
    opts_uz = [data["opt_uz_1"], data["opt_uz_2"], data["opt_uz_3"], data["opt_uz_4"]]
    await state.set_state(AdminAddQuestion.choosing_correct)
    await message.answer(t(user["lang"], "addq_correct"), reply_markup=kb_correct_choice(user["lang"], opts_uz))


@router.callback_query(F.data.startswith("addqcorrect:"), AdminAddQuestion.choosing_correct)
async def cb_addq_correct(cb: CallbackQuery, state: FSMContext):
    correct = int(cb.data.split(":")[1])
    data = await state.get_data()
    user = await get_user(cb.from_user.id)

    opts_uz = [data["opt_uz_1"], data["opt_uz_2"], data["opt_uz_3"], data["opt_uz_4"]]
    opts_ru = [data["opt_ru_1"], data["opt_ru_2"], data["opt_ru_3"], data["opt_ru_4"]]

    await add_question(
        data["subject"], data["difficulty"], data["q_uz"], data["q_ru"],
        opts_uz, opts_ru, correct, cb.from_user.id,
    )
    await state.clear()
    await safe_edit(cb, t(user["lang"], "addq_done"), kb_admin_menu(user["lang"]))
    await cb.answer()


@router.callback_query(F.data == "admin:listq")
async def cb_admin_listq(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        return
    user = await get_user(cb.from_user.id)
    rows = await list_questions(30)
    text = "📋 <b>Oxirgi 30 ta savol:</b>\n\n"
    b = InlineKeyboardBuilder()
    for qid, subj, diff, q_uz in rows:
        text += f"#{qid} [{subj}/{diff}] {q_uz[:40]}\n"
        b.button(text=f"🗑 #{qid}", callback_data=f"delq:{qid}")
    b.button(text=t(user["lang"], "back"), callback_data="menu:admin")
    b.adjust(4)
    await safe_edit(cb, text, b.as_markup())
    await cb.answer()


@router.callback_query(F.data.startswith("delq:"))
async def cb_admin_delq(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        return
    qid = int(cb.data.split(":")[1])
    await delete_question(qid)
    await cb.answer("✅ O'chirildi / Удалено")
    await cb_admin_listq(cb)


@router.callback_query(F.data == "admin:ban")
async def cb_admin_ban(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        return
    user = await get_user(cb.from_user.id)
    await state.set_state(AdminBan.waiting_id)
    await safe_edit(cb, t(user["lang"], "ban_prompt"), kb_cancel(user["lang"]))
    await cb.answer()


@router.message(AdminBan.waiting_id)
async def msg_admin_ban(message: Message, state: FSMContext):
    user = await get_user(message.from_user.id)
    await state.clear()
    try:
        target_id = int(message.text.strip())
    except ValueError:
        await message.answer(t(user["lang"], "user_not_found"), reply_markup=kb_admin_menu(user["lang"]))
        return
    target = await get_user(target_id)
    if not target:
        await message.answer(t(user["lang"], "user_not_found"), reply_markup=kb_admin_menu(user["lang"]))
        return
    new_status = not bool(target["is_banned"])
    await set_ban(target_id, new_status)
    status_text = "🚫 Banned" if new_status else "✅ Unbanned"
    await message.answer(t(user["lang"], "ban_done", status=status_text), reply_markup=kb_admin_menu(user["lang"]))


# ============================================================
# MAIN
# ============================================================
async def main():
    await init_db()
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    log.info("Bot ishga tushmoqda...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())