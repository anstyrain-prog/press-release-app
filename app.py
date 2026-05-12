import streamlit as st
import os
import io
import pandas as pd
from dotenv import load_dotenv
from docx import Document
import openai

# Загрузка переменных из .env
load_dotenv()

# --- НАСТРОЙКИ ---
FOLDER_ID = os.getenv("FOLDER_ID")
API_KEY = os.getenv("API_KEY")
ASSISTANT_ID = os.getenv("ASSISTANT_ID")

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
    "Официальный": "СТИЛЬ: ОФИЦИАЛЬНЫЙ. Строгий тон, четкая структура, максимум фактов.",
    "Медиа": "СТИЛЬ: МЕДИА. Живой язык для СМИ, акцент на общественной значимости.",
    "Соцсети": "СТИЛЬ: СОЦСЕТИ. Короткие абзацы, простой язык, эмодзи и хештеги."
}

# --- ПОДГРУЗКА БАЗЫ ПО СФЕРЕ (для подстраховки Ассистента) ---
def load_knowledge_base(sphere_name):
    kb_text = ""
    file_name = "flat_db.csv"
    file_path = os.path.join(KB_FOLDER, file_name)
    
    if not os.path.exists(file_path):
        if os.path.exists(file_name):
            file_path = file_name
        else:
            return ""

    try:
        df = pd.read_csv(file_path)
        sphere_term = sphere_name.split()[0].lower()
        mask = df['Сфера'].astype(str).str.lower().str.contains(sphere_term, case=False, na=False)
        filtered_df = df[mask]
            
        if not filtered_df.empty:
            kb_text += f"\n[ФАКТЫ ИЗ БАЗЫ - НАЙДЕНО ОБЪЕКТОВ В СФЕРЕ: {len(filtered_df)}]:\n"
            for status in ['Выполнено', 'В планах']:
                status_df = filtered_df[filtered_df['Статус'] == status]
                if not status_df.empty:
                    kb_text += f"\n--- {status.upper()} ---\n"
                    for _, row in status_df.head(40).iterrows():
                        kb_text += f"Год: {row['Год']} | Объект: {row['Объект']} | Адрес: {row['Локация']} | Описание: {row['Описание']}\n"
    except Exception:
        pass
    return kb_text[:7000]

# --- ГЕНЕРАЦИЯ ЧЕРЕЗ АССИСТЕНТА ---
def generate_press_release(message_content):
    try:
        client = openai.OpenAI(
            api_key=API_KEY,
            base_url="https://ai.api.cloud.yandex.net/v1",
            project=FOLDER_ID
        )

        response = client.responses.create(
            prompt={"id": ASSISTANT_ID},
            input=message_content,
        )
        return response.output_text
    except Exception as e:
        return f"Ошибка при обращении к Ассистенту: {e}"

def create_word_doc(text):
    doc = Document()
    doc.add_paragraph(text)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()

# --- ПОДГОТОВКА ИНТЕРФЕЙСА ---
SPHERE_OPTIONS = []
SPHERE_MAP = {}
for k, v in DEPUTIES.items():
    show_name = f"Все сферы ({v})" if "Глава" in k else f"{k} ({v})"
    SPHERE_OPTIONS.append(show_name)
    SPHERE_MAP[show_name] = k

st.set_page_config(page_title="AI-редактор пресс-релиза", layout="wide", page_icon="✍️")
st.title("✍️ AI-редактор пресс-релизов")

col1, col2 = st.columns([1, 1.2])

with col1:
    st.header("1. Ввод данных")
    sphere_show = st.selectbox("Сфера:", SPHERE_OPTIONS)
    sphere = SPHERE_MAP[sphere_show] 
    
    st.markdown("### Контекст события")
    event_text = st.text_area("Дополнительная фактура или справка (укажите здесь, о чем нужно написать):", height=200)
    
    style = st.selectbox("Выберите формат:", list(STYLE_PROMPTS.keys()))
    
    generate_btn = st.button("🚀 Сгенерировать", type="primary", use_container_width=True)

with col2:
    st.header("2. Готовый текст")
    if generate_btn:
        with st.spinner("Ассистент анализирует данные и пишет текст..."):
            
            # Фоновая загрузка объектов выбранной сферы для усиления контекста
            archive_kb = load_knowledge_base(sphere)
            
            deputy_name = DEPUTIES[sphere]
            sp_pos = f"глава г.о. Люберцы {deputy_name}" if "Глава" in sphere else f"заместитель главы {deputy_name}"
            style_instruction = STYLE_PROMPTS[style]

            # Формируем запрос для Ассистента
            final_input = f"""
ЗАДАНИЕ ДЛЯ АССИСТЕНТА:
- Стиль: {style_instruction}
- Спикер: {sp_pos}

ТЕКУЩИЙ ИНФОПОВОД ОТ ПОЛЬЗОВАТЕЛЯ:
{event_text}

ДАННЫЕ ИЗ ФАЙЛА (ЦИФРЫ И АДРЕСА В ВЫБРАННОЙ СФЕРЕ):
{archive_kb}
"""
            result = generate_press_release(final_input)
            
            st.text_area("Результат:", value=result, height=500, key="result_text")
            st.download_button("📄 Скачать в Word", data=create_word_doc(result), file_name="press_release.docx")
            st.info("Вы можете скопировать текст кнопками Ctrl+C / Ctrl+V.")
