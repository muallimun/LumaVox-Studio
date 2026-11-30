# -*- coding: utf-8 -*-
# LumaVox Studio v2.0 — 7-Language Demo & Template Dataset Registry

from __future__ import annotations
from typing import Any, Dict, List

MULTILINGUAL_BATCH_DATA: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "tr": {
        "tek_kelime": [
            {"id": "tr_kelime_0001", "metin": "Bilgelik", "not": "İsim • Tekil", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "tr_kelime_0002", "metin": "Kütüphane", "not": "İsim • Mekân", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "tr_kelime_0003", "metin": "Keşfetmek", "not": "Fiil • Mastar", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "tr_kelime_0004", "metin": "Merhamet", "not": "İsim • Erkek Çocuk", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "tr_kelime_0005", "metin": "Umut", "not": "İsim • Kız Çocuk", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "tr_harf_0006", "metin": "Ç", "not": "Alfabe • Tek harf öğretimi", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "tr_cumle_0001", "metin": "Bilgi insanın yolunu aydınlatan en güçlü ışıktır.", "not": "Eğitim cümlesi", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "tr_cumle_0002", "metin": "Annem işini çok seven, sabırlı ve çalışkan bir öğretmendir.", "not": "Kadın rolü", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "tr_cumle_0003", "metin": "Bu sabah kütüphanedeki yeni bilim kitabını inceledin mi?", "not": "Erkek rolü • Soru", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "tr_cumle_0004", "metin": "Baba, bahçedeki teleskopla bu akşam yıldızlara bakabilir miyiz?", "not": "Erkek Çocuk rolü", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "tr_cumle_0005", "metin": "Bugün müzik dersinde, [pause 350ms] [emphasis]çok güzel yeni bir şarkı[/emphasis] öğrendik!", "not": "Kız Çocuk rolü", "ses_secimi": "KC1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "tr_atasozu_0001", "metin": "Damlaya damlaya göl olur.", "not": "Birikim ve sabır", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "tr_atasozu_0002", "metin": "Kalem kılıçtan keskindir.", "not": "Bilginin gücü", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "tr_atasozu_0003", "metin": "Emek olmadan yemek olmaz.", "not": "Çalışkanlık", "ses_secimi": "IKISI", "ses_dosyasi": ""},
        ],
    },
    "en": {
        "tek_kelime": [
            {"id": "en_word_0001", "metin": "Wisdom", "not": "Noun • Core value", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "en_word_0002", "metin": "Library", "not": "Noun • Place", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "en_word_0003", "metin": "Discover", "not": "Verb • Action", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "en_word_0004", "metin": "Curiosity", "not": "Noun • Boy voice", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "en_word_0005", "metin": "Kindness", "not": "Noun • Girl voice", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "en_letter_0006", "metin": "H", "not": "Alphabet • Single letter", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "en_sent_0001", "metin": "Knowledge is a bright lantern that guides every curious mind.", "not": "Declarative", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "en_sent_0002", "metin": "My mother is a dedicated teacher who inspires her students every day.", "not": "Female voice", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "en_sent_0003", "metin": "Have you explored the new interactive science exhibition this morning?", "not": "Male • Question", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "en_sent_0004", "metin": "Look at the stars! Can we build a small telescope together, Dad?", "not": "Boy role", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "en_sent_0005", "metin": "Today at school, [pause 350ms] I finished reading [emphasis]my favorite science storybook[/emphasis]!", "not": "Girl role", "ses_secimi": "KC1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "en_prov_0001", "metin": "Actions speak louder than words.", "not": "Proverb", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "en_prov_0002", "metin": "A journey of a thousand miles begins with a single step.", "not": "Perseverance", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "en_prov_0003", "metin": "Practice makes progress.", "not": "Learning", "ses_secimi": "IKISI", "ses_dosyasi": ""},
        ],
    },
    "es": {
        "tek_kelime": [
            {"id": "es_pal_0001", "metin": "Sabiduría", "not": "Sustantivo", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "es_pal_0002", "metin": "Biblioteca", "not": "Lugar", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "es_pal_0003", "metin": "Aprender", "not": "Verbo", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "es_pal_0004", "metin": "Aventura", "not": "Voz niño", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "es_pal_0005", "metin": "Alegría", "not": "Voz niña", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "es_letra_0006", "metin": "Ñ", "not": "Alfabeto • Letra individual", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "es_ora_0001", "metin": "El conocimiento abre puertas hacia nuevos horizontes cada día.", "not": "Enunciativa", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "es_ora_0002", "metin": "Mi profesora explica cada lección con mucha paciencia y claridad.", "not": "Voz femenina", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "es_ora_0003", "metin": "¿Has leído el nuevo libro de historia en la biblioteca escolar?", "not": "Pregunta", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "es_ora_0004", "metin": "¡Papá, mira cómo vuela esa cometa sobre el parque!", "not": "Rol niño", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "es_ora_0005", "metin": "¡Hoy en la escuela, [pause 350ms] aprendimos [emphasis]una canción muy hermosa[/emphasis]!", "not": "Rol niña", "ses_secimi": "KC1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "es_ref_0001", "metin": "Quien mucho abarca, poco aprieta.", "not": "Refrán", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "es_ref_0002", "metin": "No hay mal que por bien no venga.", "not": "Optimismo", "ses_secimi": "K1", "ses_dosyasi": ""},
        ],
    },
    "fa": {
        "tek_kelime": [
            {"id": "fa_vaj_0001", "metin": "دانایی", "not": "اسم • حکمت", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "fa_vaj_0002", "metin": "کتابخانه", "not": "اسم • مکان", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "fa_vaj_0003", "metin": "آموختن", "not": "فعل • مصدر", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "fa_vaj_0004", "metin": "کنجکاوی", "not": "صدای پسر", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "fa_vaj_0005", "metin": "مهربانی", "not": "صدای دختر", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "fa_harf_0006", "metin": "گ", "not": "الفبا • آموزش تک‌حرف", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "fa_jom_0001", "metin": "دانش نوری است که مسیر زندگی انسان را روشن می‌سازد.", "not": "جمله آموزشی", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "fa_jom_0002", "metin": "مادرم معلمی دلسوز و پرتلاش است که شاگردانش را بسیار دوست دارد.", "not": "صدای زن", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "fa_jom_0003", "metin": "آیا امروز کتاب جدید علمی را در کتابخانه مطالعه کردی؟", "not": "پرسشی • مرد", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "fa_jom_0004", "metin": "پدر جان، می‌توانیم فردا با هم به موزه علوم برویم؟", "not": "نقش پسر", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "fa_jom_0005", "metin": "من امروز در کلاس، [pause 350ms] [emphasis]نقاشی بسیار زیبایی از بهار[/emphasis] کشیدم!", "not": "نقش دختر", "ses_secimi": "KC1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "fa_mas_0001", "metin": "توانا بود هر که دانا بود.", "not": "فردوسی", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "fa_mas_0002", "metin": "قطره قطره جمع گردد وانگهی دریا شود.", "not": "پشتکار", "ses_secimi": "K1", "ses_dosyasi": ""},
        ],
    },
    "fr": {
        "tek_kelime": [
            {"id": "fr_mot_0001", "metin": "Sagesse", "not": "Nom", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "fr_mot_0002", "metin": "Bibliothèque", "not": "Lieu", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "fr_mot_0003", "metin": "Découvrir", "not": "Verbe", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "fr_mot_0004", "metin": "Courage", "not": "Garçon", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "fr_mot_0005", "metin": "Harmonie", "not": "Fille", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "fr_lettre_0006", "metin": "Y", "not": "Alphabet • Lettre isolée", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "fr_phr_0001", "metin": "La lecture régulière ouvre les portes de la connaissance et de l'imagination.", "not": "Déclaratif", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "fr_phr_0002", "metin": "Notre professeure explique chaque notion avec clarté et bienveillance.", "not": "Voix féminine", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "fr_phr_0003", "metin": "As-tu visité, [pause 300ms] [emphasis]le nouveau musée des sciences[/emphasis] ce matin ?", "not": "Question", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "fr_prov_0001", "metin": "Petit à petit, l'oiseau fait son nid.", "not": "Patience", "ses_secimi": "IKISI", "ses_dosyasi": ""},
        ],
    },
    "de": {
        "tek_kelime": [
            {"id": "de_wort_0001", "metin": "Weisheit", "not": "Substantiv", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "de_wort_0002", "metin": "Bibliothek", "not": "Ort", "ses_secimi": "E1", "ses_dosyasi": ""},
            {"id": "de_wort_0003", "metin": "Entdecken", "not": "Verb", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "de_wort_0004", "metin": "Neugier", "not": "Junge", "ses_secimi": "EC1", "ses_dosyasi": ""},
            {"id": "de_wort_0005", "metin": "Freude", "not": "Mädchen", "ses_secimi": "KC1", "ses_dosyasi": ""},
            {"id": "de_buchst_0006", "metin": "ß", "not": "Alphabet • Einzelbuchstabe", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "cumle": [
            {"id": "de_satz_0001", "metin": "Wissen ist ein Licht, das unseren Weg jeden Tag erhellt.", "not": "Aussagesatz", "ses_secimi": "IKISI", "ses_dosyasi": ""},
            {"id": "de_satz_0002", "metin": "Unsere Lehrerin erklärt jede Aufgabe mit großer Geduld.", "not": "Weiblich", "ses_secimi": "K1", "ses_dosyasi": ""},
            {"id": "de_satz_0003", "metin": "Hast du heute Morgen, [pause 300ms] [emphasis]das neue spannende Wissenschaftsbuch[/emphasis] gelesen?", "not": "Frage", "ses_secimi": "E1", "ses_dosyasi": ""},
        ],
        "atasozu": [
            {"id": "de_spr_0001", "metin": "Übung macht den Meister.", "not": "Sprichwort", "ses_secimi": "IKISI", "ses_dosyasi": ""},
        ],
    },
}

MULTILINGUAL_DIALOGUES: Dict[str, List[Dict[str, Any]]] = {
    "tr": [
        {
            "id": "tr_dlg_001",
            "baslik_tr": "1. Diyalog: Ailece Bilim Müzesi Gezisi (Baba, Anne, Erkek & Kız Çocuk)",
            "satirlar": [
                {"sira": 1, "konusmaci": "Ahmet (Baba)", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "Günaydın çocuklar! Bugün hafta sonu, birlikte bilim müzesine gitmeye ne dersiniz?"},
                {"sira": 2, "konusmaci": "Elif (Anne)", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "Harika bir fikir! Orada uzay ve robotik bölümleri de yeni açılmış."},
                {"sira": 3, "konusmaci": "Kerem (Erkek Çocuk)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "Yaşasın! [pause 350ms] Baba, orada [emphasis]dev teleskopla uzak gezegenleri[/emphasis] inceleyebilir miyiz?"},
                {"sira": 4, "konusmaci": "Zeynep (Kız Çocuk)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "Ben de deney atölyesini çok merak ediyorum, hemen hazırlanalım!"},
            ],
        },
        {
            "id": "tr_dlg_002",
            "baslik_tr": "2. Diyalog: Kütüphanede Kitap Seçimi",
            "satirlar": [
                {"sira": 1, "konusmaci": "Öğretmen", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "Merhaba gençler, bu haftaki okuma saati için hangi kitapları seçtiniz?"},
                {"sira": 2, "konusmaci": "Zeynep (Kız Çocuk)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "Ben dünya tarihindeki önemli keşifleri anlatan resimli bir kitap seçtim öğretmenim."},
                {"sira": 3, "konusmaci": "Kerem (Erkek Çocuk)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "Ben de deniz altı canlılarını anlatan belgesel öykü kitabını aldım."},
            ],
        },
    ],
    "en": [
        {
            "id": "en_dlg_001",
            "baslik_tr": "1. Dialogue: Family Trip to the Science Museum (Male, Female, Boy & Girl)",
            "satirlar": [
                {"sira": 1, "konusmaci": "David (Father)", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "Good morning everyone! How about visiting the new science museum together today?"},
                {"sira": 2, "konusmaci": "Sarah (Mother)", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "That sounds wonderful! The astronomy and robotics halls just opened this week."},
                {"sira": 3, "konusmaci": "Leo (Boy)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "Awesome! [pause 350ms] Dad, can we look through [emphasis]the giant planetarium telescope[/emphasis]?"},
                {"sira": 4, "konusmaci": "Mia (Girl)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "I want to try the interactive sound wave experiments first! Let's go!"},
            ],
        },
        {
            "id": "en_dlg_002",
            "baslik_tr": "2. Dialogue: Choosing Books at the School Library",
            "satirlar": [
                {"sira": 1, "konusmaci": "Teacher", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "Welcome to the library! Which topic would you like to explore for your project?"},
                {"sira": 2, "konusmaci": "Leo (Boy)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "I picked an illustrated book about renewable energy and solar inventions."},
                {"sira": 3, "konusmaci": "Mia (Girl)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "And I found a great story collection about famous explorers!"},
            ],
        },
    ],
    "es": [
        {
            "id": "es_dlg_001",
            "baslik_tr": "1. Diálogo: Visita Familiar al Museo de Ciencias (4 Roles)",
            "satirlar": [
                {"sira": 1, "konusmaci": "Carlos (Padre)", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "¡Buenos días familia! ¿Qué les parece si hoy visitamos el museo interactivo?"},
                {"sira": 2, "konusmaci": "Elena (Madre)", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "¡Excelente idea! Dicen que la sala del universo es impresionante."},
                {"sira": 3, "konusmaci": "Mateo (Niño)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "¡Genial! [pause 350ms] ¿Podemos observar [emphasis]los planetas de cerca[/emphasis] con el telescopio?"},
                {"sira": 4, "konusmaci": "Sofía (Niña)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "¡Sí! Y yo quiero participar en el taller de experimentos musicales."},
            ],
        }
    ],
    "fa": [
        {
            "id": "fa_dlg_001",
            "baslik_tr": "۱. گفتگو: بازدید خانوادگی از موزه علوم (پدر، مادر، پسر و دختر)",
            "satirlar": [
                {"sira": 1, "konusmaci": "پدر", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "صبح بخیر بچه‌ها! چطور است امروز با هم به موزه علوم و فناوری برویم؟"},
                {"sira": 2, "konusmaci": "مادر", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "پیشنهاد بسیار خوبی است! بخش نجوم و رباتیک به‌تازگی بازگشایی شده است."},
                {"sira": 3, "konusmaci": "امیر (پسر)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "عالی است! [pause 350ms] پدر جان، می‌توانیم [emphasis]با تلسکوپ بزرگ سیاره‌ها[/emphasis] را ببینیم؟"},
                {"sira": 4, "konusmaci": "سارا (دختر)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "من هم مشتاق دیدن کارگاه آزمایش‌های علمی هستم، زودتر آماده شویم!"},
            ],
        }
    ],
    "fr": [
        {
            "id": "fr_dlg_001",
            "baslik_tr": "1. Dialogue : Sortie Familiale au Musée des Sciences (4 Rôles)",
            "satirlar": [
                {"sira": 1, "konusmaci": "Père", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "Bonjour les enfants ! Voulez-vous visiter le musée des sciences aujourd'hui ?"},
                {"sira": 2, "konusmaci": "Mère", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "Quelle bonne idée ! L'exposition sur l'espace est passionnante."},
                {"sira": 3, "konusmaci": "Lucas (Garçon)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "Super ! [pause 350ms] Est-ce qu'on pourra observer [emphasis]les étoiles brillantes au planétarium[/emphasis] ?"},
                {"sira": 4, "konusmaci": "Chloé (Fille)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "Moi, j'ai hâte de découvrir l'atelier des inventions sonores !"},
            ],
        }
    ],
    "de": [
        {
            "id": "de_dlg_001",
            "baslik_tr": "1. Dialog: Familienausflug ins Technikmuseum (4 Rollen)",
            "satirlar": [
                {"sira": 1, "konusmaci": "Vater", "cinsiyet": "E", "yas_grubu": "yetiskin", "arapca": "Guten Morgen zusammen! Wollen wir heute gemeinsam das Wissenschaftsmuseum besuchen?"},
                {"sira": 2, "konusmaci": "Mutter", "cinsiyet": "K", "yas_grubu": "yetiskin", "arapca": "Das ist eine tolle Idee! Die neue Ausstellung über Astronomie ist sehr spannend."},
                {"sira": 3, "konusmaci": "Jonas (Junge)", "cinsiyet": "E", "yas_grubu": "cocuk", "arapca": "Klasse! [pause 350ms] Können wir dort auch [emphasis]durch das große Teleskop[/emphasis] schauen?"},
                {"sira": 4, "konusmaci": "Lena (Mädchen)", "cinsiyet": "K", "yas_grubu": "cocuk", "arapca": "Und ich möchte unbedingt die Experimente zur Akustik ausprobieren!"},
            ],
        }
    ],
}

MULTILINGUAL_PASSAGES: Dict[str, List[Dict[str, Any]]] = {
    "tr": [
        {
            "id": "tr_metin_001",
            "baslik_tr": "1. Okuma Metni: Bilginin ve Okumanın Gücü",
            "satirlar": [
                {"sira": 1, "arapca": "Okumak, [pause 350ms] insan zihnini besleyen ve [emphasis]düşünce ufkunu genişleten[/emphasis] en değerli yolculuktur."},
                {"sira": 2, "arapca": "Her yeni kitap, farklı kültürleri ve bilimsel keşifleri tanımamız için yeni bir pencere açar."},
                {"sira": 3, "arapca": "[slow]Düzenli okuma alışkanlığı kazanan bireyler,[/slow] [pause 350ms] hem kendilerini hem de toplumu ileriye taşır."},
            ],
        },
        {
            "id": "tr_metin_002",
            "baslik_tr": "2. Okuma Metni: Doğal Ses ve İletişim",
            "satirlar": [
                {"sira": 1, "arapca": "Etkili bir anlatımda kelimelerin doğru telaffuzu kadar sesin sıcaklığı da önemlidir."},
                {"sira": 2, "arapca": "Cümle sonlarındaki doğal duraklar dinleyicinin anlamı kolayca kavramasını sağlar."},
                {"sira": 3, "arapca": "Stüdyo kalitesinde temizlenmiş bir ses kaydı eğitim materyallerini çok daha kalıcı kılar."},
            ],
        },
    ],
    "en": [
        {
            "id": "en_text_001",
            "baslik_tr": "1. Reading Passage: The Power of Curiosity and Reading",
            "satirlar": [
                {"sira": 1, "arapca": "Reading is a [emphasis]timeless intellectual journey[/emphasis] [pause 350ms] that nurtures imagination and deepens human understanding."},
                {"sira": 2, "arapca": "Every book opens a window onto new scientific discoveries, cultures, and perspectives."},
                {"sira": 3, "arapca": "Learners who read consistently build clarity of thought and lifelong confidence."},
            ],
        },
        {
            "id": "en_text_002",
            "baslik_tr": "2. Reading Passage: Studio Acoustics and Clear Speech",
            "satirlar": [
                {"sira": 1, "arapca": "Clear articulation and natural breathing rhythm make spoken lessons pleasant to follow."},
                {"sira": 2, "arapca": "Thoughtful pauses between clauses give listeners time to absorb key ideas."},
                {"sira": 3, "arapca": "Balanced 24kHz studio mastering preserves vocal warmth without background noise."},
            ],
        },
    ],
    "es": [
        {
            "id": "es_texto_001",
            "baslik_tr": "1. Lectura: El Valor de la Lectura Constante",
            "satirlar": [
                {"sira": 1, "arapca": "[emphasis]La lectura constante cada día[/emphasis] [pause 350ms] alimenta la curiosidad y fortalece el pensamiento crítico."},
                {"sira": 2, "arapca": "Cada página nos conecta con nuevas ideas, descubrimientos y experiencias humanas."},
                {"sira": 3, "arapca": "Aprender con voces claras y naturales facilita la comprensión en cualquier idioma."},
            ],
        }
    ],
    "fa": [
        {
            "id": "fa_matn_001",
            "baslik_tr": "۱. متن خواندنی: ارزش مطالعه و دانایی",
            "satirlar": [
                {"sira": 1, "arapca": "[emphasis]مطالعه روزانه و پیوسته[/emphasis] [pause 350ms] دریچه‌های تازه‌ای از دانش و خلاقیت را به روی انسان می‌گشاید."},
                {"sira": 2, "arapca": "هر کتاب ارزشمند حاصل تجربه‌ها و اندیشه‌های عمیق دانشمندان و نویسندگان است."},
                {"sira": 3, "arapca": "بیان روشن و لحن طبیعی، یادگیری مطالب آموزشی را بسیار دلنشین‌تر می‌کند."},
            ],
        }
    ],
    "fr": [
        {
            "id": "fr_texte_001",
            "baslik_tr": "1. Texte de Lecture : Le Plaisir d'Apprendre",
            "satirlar": [
                {"sira": 1, "arapca": "[emphasis]La curiosité intellectuelle sincère[/emphasis] [pause 350ms] est le moteur de toutes les grandes découvertes."},
                {"sira": 2, "arapca": "Lire régulièrement permet d'enrichir son vocabulaire et d'affiner sa pensée."},
                {"sira": 3, "arapca": "Une narration fluide et chaleureuse rend chaque leçon vivante et mémorable."},
            ],
        }
    ],
    "de": [
        {
            "id": "de_text_001",
            "baslik_tr": "1. Lesetext: Die Freude am Lernen",
            "satirlar": [
                {"sira": 1, "arapca": "[emphasis]Regelmäßiges und aufmerksames Lesen[/emphasis] [pause 350ms] erweitert den Horizont und stärkt die Vorstellungskraft."},
                {"sira": 2, "arapca": "Jedes gute Buch vermittelt wertvolle Erfahrungen und neue wissenschaftliche Erkenntnisse."},
                {"sira": 3, "arapca": "Eine klare Aussprache und ruhige Betonung fördern das Verständnis beim Zuhören."},
            ],
        }
    ],
}


def get_batch_examples_for_lang(
    dil_kodu: str,
    mod_kodu: str,
    ar_veriler: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    dil = str(dil_kodu or "ar").strip().lower()
    if dil == "ar":
        return [dict(x) for x in ar_veriler.get(mod_kodu, ar_veriler["cumle"])]

    havuz = MULTILINGUAL_BATCH_DATA.get(dil, MULTILINGUAL_BATCH_DATA["en"])
    if mod_kodu in havuz:
        return [dict(x) for x in havuz[mod_kodu]]

    if mod_kodu == "diyalog":
        dlgs = MULTILINGUAL_DIALOGUES.get(dil, MULTILINGUAL_DIALOGUES["en"])
        out: List[Dict[str, Any]] = []
        for g in dlgs:
            for s in g["satirlar"]:
                cins = str(s.get("cinsiyet", "E")).upper()
                cocuk = str(s.get("yas_grubu", "")) == "cocuk"
                sec = ("KC1" if cins == "K" else "EC1") if cocuk else ("K1" if cins == "K" else "E1")
                out.append({
                    "id": f"{g['id']}_s{s['sira']:02d}",
                    "grup_id": g["id"],
                    "sira": s["sira"],
                    "konusmaci": s["konusmaci"],
                    "cinsiyet": cins,
                    "metin": s["arapca"],
                    "not": g["baslik_tr"],
                    "ses_secimi": sec,
                    "ses_dosyasi": "",
                })
        return out

    if mod_kodu == "uzun_metin":
        txts = MULTILINGUAL_PASSAGES.get(dil, MULTILINGUAL_PASSAGES["en"])
        return [
            {
                "id": f"{m['id']}_s{s['sira']:02d}",
                "grup_id": m["id"],
                "sira": s["sira"],
                "metin": s["arapca"],
                "not": m["baslik_tr"],
                "ses_secimi": "E1",
                "ses_dosyasi": "",
            }
            for m in txts
            for s in m["satirlar"]
        ]

    return [dict(x) for x in havuz["cumle"]]


def get_dialogues_for_lang(dil_kodu: str, ar_default: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    dil = str(dil_kodu or "ar").strip().lower()
    kaynak = ar_default if dil == "ar" else MULTILINGUAL_DIALOGUES.get(dil, MULTILINGUAL_DIALOGUES["en"])
    return [{**d, "satirlar": [dict(s) for s in d.get("satirlar", [])]} for d in kaynak]


def get_passages_for_lang(dil_kodu: str, ar_default: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    dil = str(dil_kodu or "ar").strip().lower()
    kaynak = ar_default if dil == "ar" else MULTILINGUAL_PASSAGES.get(dil, MULTILINGUAL_PASSAGES["en"])
    return [{**m, "satirlar": [dict(s) for s in m.get("satirlar", [])]} for m in kaynak]
