"""The reference books the grammar book is checked against, with their edition details.

All are on al-Maktaba al-Shamela (shamela.ws), whose page numbering follows the printed edition
("ترقيم الكتاب موافق للمطبوع" on every book card below). A page link has the form
https://shamela.ws/book/<id>/<page id>; the printed volume and page come from the page itself.

The edition text is copied from each book's Shamela card (https://shamela.ws/book/<id>).
"""

SOURCES = {
    3284: {
        "short": "جامع الدروس العربية",
        "author": "مصطفى بن محمد سليم الغلاييني (ت 1364هـ)",
        "edition": "المكتبة العصرية، صيدا - بيروت، الطبعة الثامنة والعشرون، 1414هـ - 1993م",
        "subject": "nahw, sarf",
    },
    9904: {
        "short": "شرح ابن عقيل على ألفية ابن مالك",
        "author": "عبد الله بن عبد الرحمن ابن عقيل (ت 769هـ)",
        "edition": "تحقيق محمد محيي الدين عبد الحميد، دار التراث - القاهرة، الطبعة العشرون، 1400هـ - 1980م، 4 أجزاء",
        "subject": "nahw, sarf",
    },
    11825: {
        "short": "أوضح المسالك إلى ألفية ابن مالك",
        "author": "عبد الله بن يوسف ابن هشام الأنصاري (ت 761هـ)",
        "edition": "تحقيق بركات يوسف هبود، دار الفكر - بيروت، 1420هـ - 2000م، 4 أجزاء",
        "subject": "nahw",
    },
    11243: {
        "short": "شذا العرف في فن الصرف",
        "author": "أحمد بن محمد الحملاوي (ت 1351هـ)",
        "edition": "تحقيق نصر الله عبد الرحمن نصر الله، مكتبة الرشد - الرياض",
        "subject": "sarf",
    },
    22916: {
        "short": "الجدول في إعراب القرآن",
        "author": "محمود بن عبد الرحيم صافي (ت 1376هـ)",
        "edition": "دار الرشيد، دمشق - مؤسسة الإيمان، بيروت، الطبعة الثالثة، 1416هـ - 1995م، 16 جزءا (طبعة مزيدة بإشراف اللجنة العلمية بدار الرشيد)",
        "subject": "irab of every word, sarf",
    },
    9256: {
        "short": "جواهر البلاغة في المعاني والبيان والبديع",
        "author": "أحمد بن إبراهيم بن مصطفى الهاشمي (ت 1362هـ)",
        "edition": "ضبط وتدقيق د. يوسف الصميلي، المكتبة العصرية - بيروت",
        "subject": "balagha",
    },
    2163: {
        "short": "إعراب القرآن وبيانه",
        "author": "محيي الدين بن أحمد مصطفى درويش (ت 1403هـ)",
        "edition": "دار الإرشاد للشئون الجامعية - حمص، ودار اليمامة ودار ابن كثير - دمشق وبيروت، الطبعة الرابعة، 1415هـ، 10 مجلدات",
        "subject": "irab of every verse",
    },
    23636: {
        "short": "المفردات في غريب القرآن",
        "author": "أبو القاسم الحسين بن محمد الراغب الأصفهاني (ت 502هـ)",
        "edition": "تحقيق صفوان عدنان الداودي، دار القلم والدار الشامية - دمشق وبيروت، الطبعة الأولى، 1412هـ",
        "subject": "meanings of Quranic words",
    },
}


def page_url(book_id, page_id):
    return f"https://shamela.ws/book/{book_id}/{page_id}"
