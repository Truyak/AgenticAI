import streamlit as st
import json
import os
import pandas as pd
from pathlib import Path
from streamlit_calendar import calendar

from agents.planning_agent import generate_weekly_plan, update_plan_intensity, rename_course, rename_plan_file
from agents.feedback_agent import collect_feedback
from agents.coordinator_agent import decide_plan_intensity
from agents.plan_critic_agent import critique_plan
from agents.motivation_agent import generate_motivation_message


# -------------------------------------------------
# SAYFA AYARI
# -------------------------------------------------
st.set_page_config(
    page_title="AI Study Coach",
    page_icon="🤖",
    layout="wide"
)

# -------------------------------------------------
# YENİ YIL TEMASI (SABİT KAR)
# -------------------------------------------------
st.markdown("""
<style>
.snow-fixed {
    position: fixed;
    pointer-events: none;
    z-index: 9999;
    color: #fff;
    font-size: 2em;
    opacity: 0.6;
}
.snow-tl { top: 10px; left: 10px; }
.snow-tr { top: 10px; right: 10px; }
.snow-bl { bottom: 10px; left: 10px; }
.snow-br { bottom: 10px; right: 10px; }

/* Dashboard başlığına kar eklemiş gibi yapalım */
.stTitle::before {
    content: "❄️";
    margin-right: 10px;
}
/* Takvim event wrap ve stil ayarları */
.fc-event-title {
    white-space: normal !important;
    word-wrap: break-word !important;
    font-size: 0.85em !important;
    font-weight: 500 !important;
}
.fc-daygrid-event {
    margin-top: 2px !important;
    border-radius: 4px !important;
}
/* Hediye kutusu animasyonu */
@keyframes shake {
    0% { transform: translate(1px, 1px) rotate(0deg); }
    10% { transform: translate(-1px, -2px) rotate(-1deg); }
    20% { transform: translate(-3px, 0px) rotate(1deg); }
    30% { transform: translate(3px, 2px) rotate(0deg); }
    40% { transform: translate(1px, -1px) rotate(1deg); }
    50% { transform: translate(-1px, 2px) rotate(-1deg); }
    60% { transform: translate(-3px, 1px) rotate(0deg); }
    70% { transform: translate(3px, 1px) rotate(-1deg); }
    80% { transform: translate(-1px, -1px) rotate(1deg); }
    90% { transform: translate(1px, 2px) rotate(0deg); }
    100% { transform: translate(1px, -2px) rotate(-1deg); }
}

@keyframes open-gift {
    0% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.2); opacity: 0.8; }
    100% { transform: scale(2); opacity: 0; }
}

@keyframes reveal {
    0% { opacity: 0; transform: scale(0.5); }
    100% { opacity: 1; transform: scale(1); }
}

.gift-container {
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    z-index: 10000;
    text-align: center;
}

.gift-box {
    font-size: 100px;
    animation: shake 0.5s infinite, open-gift 3s forwards;
    animation-delay: 0s, 1s;
}

.reveal-img {
    animation: reveal 1s forwards;
    animation-delay: 2.5s;
    border-radius: 20px;
    box-shadow: 0 0 50px rgba(255,255,255,0.5);
}
</style>
<div class="snow-fixed snow-tl">❄</div>
<div class="snow-fixed snow-tr">❅</div>
<div class="snow-fixed snow-bl">❆</div>
<div class="snow-fixed snow-br">❄</div>
""", unsafe_allow_html=True)

st.title("🤖 AI Study Coach – Agent Dashboard")
col_title, col_btn1, col_btn2 = st.columns([3, 1, 1])

with col_title:
    st.caption("LLM tabanlı kişiselleştirilmiş çalışma planı sistemi")
with col_btn1:
    if st.button("❄️ Kar Yağdır"):
        st.snow()
with col_btn2:
    if st.button("🎁 Beni Şaşırt"):
        st.session_state["show_surprise"] = True

if st.session_state.get("show_surprise"):
    surprise_placeholder = st.empty()
    with surprise_placeholder.container():
        st.markdown('<div class="gift-container"><div class="gift-box">🎁</div></div>', unsafe_allow_html=True)
        import time
        import base64
        
        # Resmi base64'e çevirip CSS içinde gösterelim ki temiz olsun
        def get_base64(bin_file):
            with open(bin_file, 'rb') as f:
                data = f.read()
            return base64.b64encode(data).decode()
        
        try:
            img_b64 = get_base64("surprise.png")
            st.markdown(f"""
                <div class="gift-container">
                    <img src="data:image/png;base64,{img_b64}" class="reveal-img" style="width: 500px;">
                </div>
            """, unsafe_allow_html=True)
        except:
            st.markdown('<div class="gift-container"><h1 class="reveal-img">🎄 Mutlu Yıllar! 🎄</h1></div>', unsafe_allow_html=True)
        
        # 7 saniye sonra temizle
        time.sleep(7)
        st.session_state["show_surprise"] = False
        st.rerun()

# -------------------------------------------------
# YARDIMCI
# -------------------------------------------------
def load_plan(file_path="plan.json"):
    if not os.path.exists(file_path):
        return None
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def get_all_courses():
    plans_dir = Path("plans")
    if not plans_dir.exists():
        return []
    courses = []
    for d in plans_dir.iterdir():
        if d.is_dir():
            # En son plan dosyasından gerçek ismi almayı dene
            latest_plan = sorted(d.glob("*.json"))
            if latest_plan:
                try:
                    with open(latest_plan[-1], "r", encoding="utf-8") as f:
                        data = json.load(f)
                        courses.append(data.get("course", d.name.replace("_", " ")))
                except:
                    courses.append(d.name.replace("_", " "))
            else:
                courses.append(d.name.replace("_", " "))
    return courses

def get_course_plans(course_display_name):
    safe_name = course_display_name.replace(" ", "_").replace("/", "_").replace("\\", "_")
    course_path = Path("plans") / safe_name
    if not course_path.exists():
        return []
    return sorted([f.name for f in course_path.glob("*.json")], reverse=True)

# -------------------------------------------------
# SEKME YAPISI
# -------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📅 Plan Oluştur",
    "🧠 Geri Bildirim",
    "📊 Plan Görüntüleme",
    "🗓️ Takvim",
    "🧪 Agent Analizi"
])

# =================================================
# 1️⃣ PLAN OLUŞTUR
# =================================================
with tab1:
    st.subheader("📅 Haftalık Çalışma Planı Oluştur")

    course = st.text_input("Ders Adı", placeholder="Örn: C Programlama, Java, Algoritmalar")
    exam_date = st.date_input("Sınav Tarihi")
    daily_hours = st.slider("Günlük Çalışma Saati", 1, 12, 4)

    if st.button("📌 Planı Oluştur"):
        if not course.strip():
            st.warning("Lütfen ders adı giriniz.")
        else:
            with st.spinner("🤖 Koçunuz haftalık çalışma planınızı hazırlıyor..."):
                generate_weekly_plan(
                    course,
                    exam_date.strftime("%Y-%m-%d"),
                    daily_hours
                )
            st.success("✅ Plan başarıyla oluşturuldu (plan.json)")

# =================================================
# 2️⃣ GERİ BİLDİRİM  ✅ DÜZELTİLEN KISIM
# =================================================
with tab2:
    courses = get_all_courses()
    selected_courses = st.multiselect("🎯 Hangi dersler için geri bildirim veriyorsun?", courses if courses else ["Henüz bir plan yok"])

    feedback_text = st.text_area(
        "Bugünkü çalışma durumunu anlat",
        placeholder="Örn: Bugün odaklanmakta zorlandım, verim düşüktü."
    )

    if st.button("📨 Geri Bildirimi Gönder"):
        if not courses:
            st.error("Önce bir plan oluşturmalısın.")
        elif not selected_courses:
            st.warning("Lütfen en az bir ders seçin.")
        else:
            with st.spinner("🤖 Koç geri bildiriminizi analiz ediyor..."):
                result = collect_feedback(feedback_text)
            
            st.session_state["feedback_result"] = result
            st.session_state["target_courses"] = selected_courses

    if "feedback_result" in st.session_state:
        result = st.session_state["feedback_result"]
        target_courses = st.session_state["target_courses"]
        
        emotion = result.get("emotion", {})
        severity = result.get("severity", {})
        decision = result.get("decision", {})

        st.write("---")
        st.write("🎭 **Duygu Analizi:**", emotion)
        st.warning(f"⚠️ **Ciddiyet:** {severity.get('severity')} — {severity.get('reason')}")
        st.info(f"🧭 **Koordinatör Kararı:** {decision.get('decision')} (Çarpan: {decision.get('multiplier')})")
        st.caption(f"Gerekçe: {decision.get('reason')}")

        if decision.get("multiplier") != 1.0:
            st.markdown(f"### 🤖 Plan Değişikliği Önerisi")
            st.write(f"Koordinatör, seçili dersler ({', '.join(target_courses)}) için yoğunluğu **%{int(decision.get('multiplier')*100)}** oranına çekmeyi öneriyor.")
            
            col_apply, col_keep = st.columns(2)
            with col_apply:
                if st.button("✅ Değişikliği Uygula"):
                    for course in target_courses:
                        update_plan_intensity(decision.get("multiplier", 1.0), course)
                    st.success("✅ Seçili tüm planlar güncellendi!")
                    del st.session_state["feedback_result"]
                    st.rerun()
            with col_keep:
                if st.button("❌ Mevcut Planı Koru"):
                    st.info("Değişiklik reddedildi, mevcut plan korundu.")
                    del st.session_state["feedback_result"]
                    st.rerun()
        else:
            st.success("✅ Hafif geri bildirim. Plan değişikliğine gerek görülmedi. İyi çalışmalar!")
            if st.button("Tamam"):
                del st.session_state["feedback_result"]
                st.rerun()


# =================================================
# 3️⃣ PLAN GÖRÜNTÜLEME
# =================================================
with tab3:
    st.subheader("📅 Plan Arşivi")

    courses = get_all_courses()
    
    if not courses:
        st.info("Henüz hiçbir plan oluşturulmamış.")
    else:
        col1, col2 = st.columns(2)
        with col1:
            selected_course = st.selectbox("📂 Ders Seçin", courses)
        
        if selected_course:
            course_plans = get_course_plans(selected_course)
            with col2:
                selected_file = st.selectbox(
                    "📄 Plan Versiyonu", 
                    course_plans,
                    format_func=lambda x: x.replace(".json", "")
                )
            
            if selected_file:
                safe_name = selected_course.replace(" ", "_").replace("/", "_").replace("\\", "_")
                plan_path = Path("plans") / safe_name / selected_file
                plan = load_plan(plan_path)
                
                if plan:
                    st.markdown("---")
                    col_info, col_del = st.columns([4, 1])
                    with col_info:
                        st.markdown(f"### 📘 {plan.get('course')} - Plan Detayı")
                        st.write(f"**🕒 Oluşturulma:** {plan.get('generated_at')}")
                        if plan.get("updated_at"):
                            st.write(f"**🔄 Son Güncelleme:** {plan.get('updated_at')} (Çarpan: {plan.get('last_multiplier', 'N/A')})")
                    
                    with col_del:
                        if st.button("🗑️ Planı Sil", key=f"del_{selected_file}"):
                            os.remove(plan_path)
                            # Eğer klasör boşsa sil
                            safe_name = selected_course.replace(" ", "_").replace("/", "_").replace("\\", "_")
                            course_dir = Path("plans") / safe_name
                            if course_dir.exists() and not any(course_dir.iterdir()):
                                course_dir.rmdir()
                            st.success("Plan silindi. Sayfa yenileniyor...")
                            st.rerun()

                    with st.expander("⚙️ Ders Ayarları"):
                        # Dersi yeniden adlandır
                        new_course_name = st.text_input("Dersi Yeniden Adlandır", value=selected_course)
                        if st.button("💾 Ders İsmini Güncelle"):
                            success, msg = rename_course(selected_course, new_course_name)
                            if success:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                        
                        st.divider()
                        
                        # Plan dosyasını yeniden adlandır
                        current_file_display = selected_file.replace(".json", "")
                        new_file_name = st.text_input("Plan Versiyonunu Yeniden Adlandır", value=current_file_display)
                        if st.button("💾 Versiyon İsmini Güncelle"):
                            success, msg = rename_plan_file(selected_course, selected_file, new_file_name)
                            if success:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

                    st.write(f"**📅 Sınav Tarihi:** {plan.get('exam_date')} | **⏰ Günlük Saat:** {plan.get('daily_hours')}")


                    rows = []
                    for day in plan.get("schedule", []):
                        for block in day.get("blocks", []):
                            rows.append({
                                "Tarih": day.get("date"),
                                "Konu": block.get("topic"),
                                "Saat": block.get("hours")
                            })

                    df = pd.DataFrame(rows)
                    st.dataframe(df)


# =================================================
# 4️⃣ TAKVİM GÖRÜNÜMÜ
# =================================================
with tab4:
    st.subheader("🗓️ Çalışma Takvimi")
    
    courses = get_all_courses()
    if not courses:
        st.info("Henüz bir plan yok.")
    else:
        selected_courses = st.multiselect("📅 Takvimde görmek istediğiniz dersleri seçin", courses, key="cal_courses")
        
        if selected_courses:
            all_calendar_events = []
            
            # Dersler için renk paleti
            course_colors = ["#1E88E5", "#D81B60", "#43A047", "#FB8C00", "#8E24AA", "#00ACC1"]
            
            for idx, course_name in enumerate(selected_courses):
                safe_name = course_name.replace(" ", "_").replace("/", "_").replace("\\", "_")
                folder_path = Path("plans") / safe_name
                
                if folder_path.exists():
                    files = sorted(folder_path.glob("*.json"))
                    if files:
                        plan_path = files[-1] # En güncel versiyonu al
                        plan_data = load_plan(plan_path)
                        
                        if plan_data:
                            color = course_colors[idx % len(course_colors)]
                            for day in plan_data.get("schedule", []):
                                date_str = day.get("date")
                                for block in day.get("blocks", []):
                                    all_calendar_events.append({
                                        "title": f"⏰ {block.get('hours')}s | {block.get('topic')}",
                                        "start": date_str,
                                        "end": date_str,
                                        "allDay": True,
                                        "backgroundColor": color,
                                        "borderColor": color,
                                        "extendedProps": {"course": course_name}
                                    })
            
            if not all_calendar_events:
                st.warning("Seçili dersler için plan verisi bulunamadı.")
            else:
                calendar_options = {
                    "headerToolbar": {
                        "left": "prev,next today",
                        "center": "title",
                        "right": "dayGridMonth,dayGridWeek"
                    },
                    "initialView": "dayGridMonth",
                    "selectable": True,
                    "themeSystem": "standard",
                    "height": "auto",
                    "fixedWeekCount": False,
                    "eventDisplay": "block",
                }
                
                # Seçilen derslerin isimlerinden bir key üretelim ki seçim değişince takvim yenilensin
                cal_key = "_".join([c[:3] for c in selected_courses])
                calendar(events=all_calendar_events, options=calendar_options, key=f"calendar_{cal_key}")

                # RENK LEGENDI (TAKIM ANAHTARI)
                st.markdown("---")
                st.markdown("### 🎨 Ders Renk Anahtarı")
                legend_cols = st.columns(len(selected_courses))
                for i, course in enumerate(selected_courses):
                    color = course_colors[i % len(course_colors)]
                    with legend_cols[i]:
                        st.markdown(f"""
                            <div style="display: flex; align-items: center; gap: 10px;">
                                <div style="width: 20px; height: 20px; background-color: {color}; border-radius: 4px;"></div>
                                <span>{course}</span>
                            </div>
                        """, unsafe_allow_html=True)
        else:
            st.info("Lütfen takvimde görüntülemek için en az bir ders seçin.")

# =================================================
# 5️⃣ AGENT ANALİZİ
# =================================================
with tab5:
    st.subheader("🧪 Agent Analizi")

    courses = get_all_courses()
    selected_course = st.selectbox("🎯 Analiz edilecek dersi seçin", courses, key="analiz_course")
    
    selected_file = None
    if selected_course:
        course_plans = get_course_plans(selected_course)
        selected_file = st.selectbox("📄 Analiz edilecek versiyon", course_plans, key="analiz_file", format_func=lambda x: x.replace(".json", ""))

    safe_name = selected_course.replace(" ", "_").replace("/", "_").replace("\\", "_") if selected_course else ""
    target_path = Path("plans") / safe_name / selected_file if selected_file else None

    if st.button("🧭 Plan Yoğunluğunu Değerlendir"):
        with st.spinner("🤖 Plan yoğunluğu değerlendiriliyor..."):
            # Değerlendirme için şimdilik global mantık çalışıyor ama veriyi buradan alabiliriz
            decision = decide_plan_intensity()
        st.info(f"**Karar:** {decision['decision']} | **Çarpan:** {decision['multiplier']}")
        st.caption(decision["reason"])

    if st.button("🧪 Planı Eleştir"):
        if not target_path:
            st.warning("Lütfen önce bir plan seçin.")
        else:
            with st.spinner("🤖 Eleştirmen planınızı inceliyor..."):
                critique = critique_plan(target_path)
                st.session_state["last_critique"] = critique
                st.session_state["critiqued_file"] = str(target_path)

    if "last_critique" in st.session_state:
        critique = st.session_state["last_critique"]
        critiqued_file = st.session_state.get("critiqued_file")

        if critique.get("status") == "no_plan":
            st.warning(critique["comment"])
        elif critique.get("status") == "invalid_plan" or critique.get("status") == "parse_error":
            st.error(critique.get("comment", "Bir hata oluştu."))
        else:
            st.metric("Genel Kalite", critique["overall_quality"])
            st.write("⚖️ **Yük Dengesi:**", critique["load_balance"])
            st.write("✅ **Güçlü Yönler:**", f" {', '.join(critique['strengths'])}")
            st.write("❌ **Zayıf Yönler:**", f" {', '.join(critique['weaknesses'])}")
            st.info("💡 **Öneri:** " + critique["suggestion"])

            improvement = critique.get("proposed_improvement")
            if improvement and improvement.get("action") == "multiplier":
                st.markdown("---")
                st.markdown("### ✨ Önerilen İyileştirme")
                st.write(f"**Gerekçe:** {improvement['reason_for_action']}")
                st.write(f"**Öneri:** Yoğunluğu **%{int(improvement['value']*100)}** oranına güncellemek.")
                
                if st.button("🚀 Bu İyileştirmeyi Uygula"):
                    # İyileştirmeyi seçili dosyaya uygula
                    update_plan_intensity(improvement["value"], specific_path=Path(critiqued_file))
                    st.success(f"✅ İyileştirme '{Path(critiqued_file).name}' için uygulandı! Plan güncellendi.")
                    del st.session_state["last_critique"]
                    st.rerun()

    st.markdown("---")
    if st.button("✨ Günlük Motivasyon Al"):
        with st.spinner("🤖 Koçunuz sizin için bir mesaj hazırlıyor..."):
            msg = generate_motivation_message("analiz edildi")
            st.session_state["mo_msg"] = msg
    
    if "mo_msg" in st.session_state:
        st.success(st.session_state["mo_msg"])


# -------------------------------------------------
# ALT BİLGİ
# -------------------------------------------------
st.markdown("---")
st.caption("🚀 Bir Fatih Göral ve Kerem Özcan Projesidir. Tüm Hakları Saklıdır.")
st.caption("Bu arayüz yalnızca girdi/çıktı katmanıdır. Tüm kararlar agent’lar tarafından verilir.")
