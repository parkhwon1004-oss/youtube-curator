
import streamlit as st
import yt_dlp
import whisper
import os
import re
from hanspell import spell_checker

# --- 기본 설정 ---
st.set_page_config(page_title="Global Content Factory V4", page_icon="🌏")
st.title("🌏 글로벌 콘텐츠 팩토리: 다국어 선택 추출기")
st.markdown("### 🇰🇷 한국어 / 🇺🇸 영어 / 🇮🇳 힌디어 선택 추출")

# --- 함수 정의 ---
def clean_vtt_text(vtt_content):
    lines = vtt_content.splitlines()
    text_lines = []
    seen = set()
    for line in lines:
        if '-->' in line or line.strip() == '' or line.startswith('WEBVTT') or line.isdigit():
            continue
        clean_line = re.sub(r'<[^>]+>', '', line).strip()
        clean_line = clean_line.replace('&nbsp;', ' ')
        if clean_line and clean_line not in seen:
            text_lines.append(clean_line)
            seen.add(clean_line)
    return " ".join(text_lines)

def correct_text_korean(text):
    if not text: return ""
    try:
        corrected_text = ""
        chunks = [text[i:i+400] for i in range(0, len(text), 400)]
        for chunk in chunks:
            result = spell_checker.check(chunk)
            corrected_text += result.checked
        return corrected_text
    except:
        return text

def process_video(url, selected_langs, do_spellcheck):
    status_text = st.empty()
    progress_bar = st.progress(0)
    
    lang_map = {"한국어": "ko", "영어": "en", "힌디어": "hi"}
    target_codes = [lang_map[l] for l in selected_langs]
    results = {}
    video_title = "Unknown"
    thumbnail = ""
    source_type = ""

    # 1. 자막 다운로드
    status_text.text(f"🔍 선택 언어 자막 검색 중...")
    
    # 기존 파일 정리
    for c in ['ko', 'en', 'hi']:
        if os.path.exists(f'temp_sub.{c}.vtt'): os.remove(f'temp_sub.{c}.vtt')

    ydl_opts = {
        'skip_download': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'subtitleslangs': target_codes,
        'outtmpl': 'temp_sub',
        'quiet': True
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
            video_title = info.get('title', '제목 없음')
            thumbnail = info.get('thumbnail', '')
        except Exception as e:
            st.error(f"Error: {e}")
            return None, None, None, None

    progress_bar.progress(40)
    
    # 2. 자막 파일 확인
    found_any = False
    for name in selected_langs:
        code = lang_map[name]
        fname = f'temp_sub.{code}.vtt'
        if os.path.exists(fname):
            with open(fname, 'r', encoding='utf-8') as f:
                content = clean_vtt_text(f.read())
                if code == 'ko' and do_spellcheck:
                    status_text.text("✨ 한국어 문법 교정 중...")
                    content = correct_text_korean(content)
                results[name] = content
                found_any = True
    
    if found_any:
        source_type = "📝 유튜브 자막 (자동번역 포함)"
    else:
        # 3. AI 백업
        status_text.text("🤖 자막 없음. AI 음성 분석 시작...")
        source_type = "🧠 AI 음성 인식"
        ydl_audio = {'format': 'bestaudio/best', 'outtmpl': 'audio.mp3', 'quiet': True, 'overwrites': True}
        with yt_dlp.YoutubeDL(ydl_audio) as ydl:
            ydl.download([url])
        
        model = whisper.load_model("base")
        res = model.transcribe("audio.mp3")
        results["AI 분석 결과"] = res["text"]
        
    progress_bar.progress(100)
    status_text.success("완료!")
    return results, video_title, thumbnail, source_type

# --- 화면 UI ---
with st.sidebar:
    st.header("⚙️ 설정")
    langs = st.multiselect("추출할 언어", ["한국어", "영어", "힌디어"], default=["한국어", "영어"])
    check_spell = st.checkbox("한국어 문법 교정", value=True)

url = st.text_input("YouTube 링크:")

if st.button("🚀 분석 시작"):
    if url and langs:
        with st.spinner('작업 중...'):
            res, tit, thm, src = process_video(url, langs, check_spell)
            if tit:
                st.image(thm, width=300)
                st.subheader(tit)
                st.caption(f"소스: {src}")
                
                tabs = st.tabs(list(res.keys()))
                for i, (k, v) in enumerate(res.items()):
                    with tabs[i]:
                        st.text_area(k, v, height=400)
                        st.download_button(f"다운로드 {k}", v, f"{k}.txt")
    elif not langs:
        st.warning("언어를 선택해주세요.")
    else:
        st.warning("링크를 입력해주세요.")
