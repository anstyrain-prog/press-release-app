import streamlit as st
import requests
import os
import pandas as pd
import re
from dotenv import load_dotenv
load_dotenv()

# --- НАСТРОЙКИ ---
FOLDER_ID = os.getenv("FOLDER_ID")
API_KEY = os.getenv("API_KEY")

DEPUTIES = {
    "Глава г.о. (Владимир Волков)": "Владимир Волков",
    "Строительство": "Виталий Синчук",
    "Образование и соцподдержка": "Виктория Бунтина",
    "СВО и здравоохранение": "Юлия Арсентьева",
    "Культура, экономика, финансы": "Илья Мотовилов",
    "ЖКХ": "Алена Ильницкая",
    "Благоустройство и экология": "Геннадий Голованов",
    "Безопасность, ГО и ЧС": "Константин Карпов",
    "Транспорт и дороги": "Александр Сорокин",
    "Реклама и НТО": "Ирина Марченко",
    "Молодежная и терполитика": "Наталия Тышкунова",
    "Спорт": "Андрей Сыров",
    "Промышленность": "Андрей Сыров",
    "Имущественные вопросы": "Андрей Сыров"
}

KB_FOLDER = "KnowledgeBase"
if not os.path.exists(KB_FOLDER):
    os.makedirs(KB_FOLDER)

# --- ТВОИ СТИЛИ ---
STYLE_PROMPTS = {
    "Официальный": """
СТИЛЬ: ОФИЦИАЛЬНЫЙ
- Строгий, нейтральный тон
- Четкая структура
- Минимум эмоций, максимум фактов
- Допустим деловой стиль без перегрузки
""",
    "Медиа": """
СТИЛЬ: МЕДИА
- Живой, понятный язык
- Как новость для интернет-СМИ
- Акцент на пользе для жителей
- Без канцелярита
""",
    "Соцсети": """
СТИЛЬ: СОЦСЕТИ
- Короткие абзацы
- Простой разговорный язык
- Легкая эмоциональность допустима
- В конце — вывод для жителей
- Без эмодзи и хештегов

ИЗМЕНИ СТРУКТУРУ:
1. Короткий заголовок (до 8 слов)
2. Лид (1–2 предложения)
3. 2–3 коротких абзаца
4. Цитата можно встроить
5. Итог для жителей
"""
}

# --- ПОИСК ПО БАЗЕ ---
def load_knowledge_base(sphere_name, db_keyword=""):
    kb_text = ""
    file_name = "flat_db.csv"
    file_path = os.path.join(KB_FOLDER, file_name)
    if not os.path.exists(file_path):
        if os.path.exists(file_name):
            file_path = file_name
        else:
            return "ВНИМАНИЕ: База flat_db.csv не найдена!"
    try:
        df = pd.read_csv(file_path)
        if db_keyword:
            keyword = db_keyword.strip().lower()
            if len(keyword) >= 6:
                part = keyword[:6]  # Например, "контей"
            else:
                part = keyword
            mask = (
                df['Теги'].astype(str).str.lower().str.contains(part, na=False) |
                df['Объект'].astype(str).str.lower().str.contains(part, na=False) |
                df['Описание'].astype(str).str.lower().str.contains(part, na=False)
            )
            filtered_df = df[mask]
        else:
            sphere_term = sphere_name.split()[0].lower()
            mask = df['Сфера'].astype(str).str.lower().str.contains(sphere_term, case=False, na=False)
            filtered_df = df[mask]
        if not filtered_df.empty:
            kb_text += f"\n[ДАННЫЕ ИЗ БАЗЫ - НАЙДЕНО ОБЪЕКТОВ: {len(filtered_df)}]:\n"
            for status in ['Выполнено', 'В планах']:
                status_df = filtered_df[filtered_df['Статус'] == status]
                if not status_df.empty:
                    kb_text += f"\n--- {status.upper()} ---\n"
                    for _, row in status_df.head(40).iterrows():
                        kb_text += f"Год: {row['Год']} | Объект: {row['Объект']} | Адрес: {row['Локация']} | Описание: {row['Описание']}\n"
        else:
            kb_text += "\n[В БАЗЕ НИЧЕГО НЕ НАЙДЕНО ПО ЭТОМУ СЛОВУ]\n"
    except Exception as e:
        return f"Ошибка чтения БД: {e}"
    return kb_text[:7500]

# --- ГЕНЕРАЦИЯ ---
def generate_press_release(prompt_text):
    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    headers = {"Authorization": f"Api-Key {API_KEY}", "x-folder-id": FOLDER_ID}
    data = {
        "modelUri": f"gpt://{FOLDER_ID}/yandexgpt/latest",
        "completionOptions": {"stream": False, "temperature": 0.3, "maxTokens": "2000"},
        "messages": [
            {
                "role": "system",
                "text": """Ты — профессиональный шеф-редактор пресс-службы администрации.
Твоя задача писать связные, качественные тексты.
Категорически запрещено делать длинные списки. Обобщай информацию, делай её удобной для чтения."""
            },
            {"role": "user", "text": prompt_text}
        ]
    }
    response = requests.post(url, headers=headers, json=data)
    if response.status_code == 200:
        return response.json()['result']['alternatives'][0]['message']['text']
    return f"Ошибка: {response.text}"

# --- Готовим красивые названия сфер для интерфейса ---
SPHERE_OPTIONS = []
SPHERE_MAP = {}
for k, v in DEPUTIES.items():
    if "Глава" in k:
        show_name = f"Все сферы ({v})"
    else:
        show_name = f"{k} ({v})"
    SPHERE_OPTIONS.append(show_name)
    SPHERE_MAP[show_name] = k

# --- ИНТЕРФЕЙС ---
st.set_page_config(page_title="AI-редактор пресс-релизов", layout="wide", page_icon="✍️")
st.title("✍️ AI-редактор пресс-релизов")

col1, col2 = st.columns([1, 1.2])

with col1:
    st.header("1. Ввод данных")
    sphere_show = st.selectbox("Сфера:", SPHERE_OPTIONS)
    sphere = SPHERE_MAP[sphere_show]  # старый идентификатор для всей логики!

    st.markdown("### Что ищем в базе?")
    db_keyword = st.text_input("Одно-два слова (например: 'капитальный ремонт' или 'лифт'):")
    st.markdown("### Текст справки / инфоповод")
    event_text = st.text_area(
        "Вставьте сюда ваш черновик или фактуру (можно оставить пустым, если данных из базы достаточно):",
        height=200
    )
    style = st.selectbox("Стиль:", list(STYLE_PROMPTS.keys()))
    use_kb = st.checkbox("Использовать базу данных (flat_db.csv)", value=True)
    use_gov = st.checkbox("Упомянуть Губернатора", value=True)
    generate_btn = st.button("🚀 Сгенерировать", type="primary", use_container_width=True)

with col2:
    st.header("2. Результат")
    if generate_btn:
        with st.spinner("Ищу в базе и пишу текст..."):
            archive_kb = load_knowledge_base(sphere, db_keyword) if use_kb else ""
            if "[В БАЗЕ НИЧЕГО НЕ НАЙДЕНО" in archive_kb:
                st.warning(f"Внимание: по словам '{db_keyword}' в базе ничего не найдено. Текст сгенерирован только по вашей справке.")
            else:
                st.success("Данные из базы успешно загружены и проанализированы!")

            deputy_name = DEPUTIES[sphere]
            sp_pos = f"глава городского округа Люберцы {deputy_name}" if "Глава" in sphere else f"заместитель главы городского округа Люберцы {deputy_name}"
            gov_phrase = "Работы ведутся по поручению губернатора Московской области Андрея Воробьева." if use_gov else ""
            style_block = STYLE_PROMPTS[style]

            final_prompt = f"""
{style_block}

ДАННЫЕ ОТ ПОЛЬЗОВАТЕЛЯ:
{event_text}

БАЗА ДАННЫХ (Планы и итоги):
{archive_kb}

СТРУКТУРА:
1. Заголовок: ПРОПИСНЫМИ БУКВАМИ. Строго без символов # или *. Обязательно добавь в заголовок цифру общего количества объектов (планов) из базы.
2. Лид: Одно-два предложения о сути новости.
3. Основная часть: Назови ТОЧНОЕ общее количество объектов на текущий год. Приведи 2-3 адреса в качестве примера и опиши виды работ. КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО делать списки адресов столбиком!
4. Цитата: «...», — пояснил {sp_pos}. В цитате спикер ОБЯЗАН назвать ТОЧНУЮ цифру планов (например: "В этом году мы отремонтируем 95 подъездов...").
5. Бэкграунд: Если в базе есть раздел 'ВЫПОЛНЕНО' (за 2025 год) — ОБЯЗАТЕЛЬНО укажи точное количество завершённых объектов и кратко перечисли, что было сделано. {gov_phrase}

ЖЕСТКИЕ ПРАВИЛА:
- НИКАКИХ символов разметки (решеток #, звездочек *).
- НИКАКИХ маркированных списков (буллитов). Только классические абзацы текста.
- ЗАПРЕЩЕНО заменять конкретные цифры словами "несколько", "ряд", "множество". Пиши точные числа из базы, даже если они повторяются в заголовке и цитате.
"""
            result = generate_press_release(final_prompt)
            st.text_area("Текст:", value=result, height=500, key="result_text")
            st.info("Чтобы скопировать текст, выделите его и нажмите Ctrl+C (или Cmd+C на Mac).")