import os

import re

import hmac

import sqlite3

import secrets

from datetime import datetime, date

from functools import wraps



from flask import (

    Flask, request, redirect, url_for, session, flash,

    abort, render_template_string

)

from jinja2 import DictLoader



# =========================================================

# TRAVELT TO CHINA - Flask website

# =========================================================



app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "CHANGE_THIS_SECRET_KEY_BEFORE_PUBLISHING")

app.config.update(

    SESSION_COOKIE_HTTPONLY=True,

    SESSION_COOKIE_SAMESITE="Lax",

    MAX_CONTENT_LENGTH=2 * 1024 * 1024

)



DB_FILE = os.environ.get("TRAVEL_DB", os.path.join(app.root_path, "travel.db"))

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")



# Put a real airplane video at static/plane.mp4

VIDEO_FILE = os.path.join(app.root_path, "static", "plane.mp4")





def connect_db():

    conn = sqlite3.connect(DB_FILE)

    conn.row_factory = sqlite3.Row

    return conn





def init_db():

    with connect_db() as conn:

        conn.execute("""

            CREATE TABLE IF NOT EXISTS travel_requests (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                full_name TEXT NOT NULL,

                phone TEXT NOT NULL,

                email TEXT,

                trip_type TEXT NOT NULL,

                destination TEXT NOT NULL,

                travel_date TEXT,

                travelers INTEGER NOT NULL,

                budget TEXT,

                notes TEXT,

                status TEXT NOT NULL DEFAULT 'جديد',

                created_at TEXT NOT NULL

            )

        """)





init_db()





def csrf():

    if "csrf_token" not in session:

        session["csrf_token"] = secrets.token_urlsafe(32)

    return session["csrf_token"]





def verify_csrf():

    submitted = request.form.get("csrf_token", "")

    saved = session.get("csrf_token", "")

    if not saved or not submitted or not hmac.compare_digest(saved, submitted):

        abort(400, "انتهت صلاحية النموذج. أعد تحميل الصفحة وحاول مرة أخرى.")





def admin_only(fn):

    @wraps(fn)

    def wrapper(*args, **kwargs):

        if session.get("is_admin") is not True:

            return redirect(url_for("admin_login"))

        return fn(*args, **kwargs)

    return wrapper





def clean(value, limit=500):

    return (value or "").strip()[:limit]





def render_page(template, title, **context):

    return render_template_string(

        template,

        title=title,

        csrf_token=csrf(),

        video_exists=os.path.exists(VIDEO_FILE),

        **context

    )





# =========================================================

# DESIGN

# =========================================================



CSS = r"""

@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800;900&display=swap');

:root{

 --gold:#bd9850;--gold2:#e2c987;--ink:#25231f;--muted:#77736b;

 --cream:#fbfaf7;--white:#fff;--line:#eee8dc;--green:#2b8b62;

}

*{box-sizing:border-box}

html{scroll-behavior:smooth}

body{margin:0;background:var(--cream);color:var(--ink);font-family:'Cairo',Arial,sans-serif;direction:rtl}

a{text-decoration:none;color:inherit}

button,input,select,textarea{font:inherit}

button{cursor:pointer}

.container{width:min(1160px,90%);margin:auto}

.navbar{height:82px;background:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 5%;position:sticky;top:0;z-index:20;box-shadow:0 3px 20px #1d1a130b}

.brand{font-weight:900;color:var(--gold);font-size:23px;direction:ltr;white-space:nowrap;letter-spacing:.3px}

.navlinks{display:flex;align-items:center;gap:22px;flex-wrap:wrap}

.navlinks a{font-size:13px;font-weight:700;transition:.2s}

.navlinks a:hover{color:var(--gold)}

.btn{display:inline-flex;justify-content:center;align-items:center;gap:8px;background:linear-gradient(130deg,var(--gold2),#aa8038);color:white;border:0;border-radius:7px;padding:13px 25px;font-weight:800;transition:.25s;box-shadow:0 7px 20px #bd98502b}

.btn:hover{transform:translateY(-3px);box-shadow:0 10px 24px #bd985050}

.btn-outline{background:transparent;border:1px solid var(--gold);color:var(--gold);box-shadow:none}

.hero{height:650px;min-height:520px;position:relative;display:grid;place-items:center;text-align:center;color:#fff;overflow:hidden;background:linear-gradient(90deg,#17140f9c,#17140f50,#17140f9c),#252525 center/cover}

.hero video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}

.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#17140f9c,#17140f50,#17140f9c)}

.hero-content{position:relative;z-index:2;width:min(850px,90%);animation:rise 1.1s ease both}

.image-fallback{background:linear-gradient(135deg,#f5ebd7,#d9b26b);display:grid;place-items:center;color:#5c4314;font-weight:800}

.eyebrow{color:#f0d99e;font-weight:800;letter-spacing:2px;font-size:13px}

.hero h1{font-size:clamp(38px,6vw,72px);line-height:1.35;margin:16px 0}

.hero h1 span{color:#e7c77e}

.hero p{font-size:18px;line-height:2;color:#f5f2eb;margin:0 auto 28px;max-width:700px}

@keyframes rise{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:translateY(0)}}

.intro{position:fixed;inset:0;z-index:1000;background:linear-gradient(120deg,#0b0a09,#1a120d,#0d0d0d);display:grid;place-items:center;color:#fff;overflow:hidden;transition:opacity .9s,visibility .9s}

.intro.hidden{opacity:0;visibility:hidden;pointer-events:none}

.intro video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}

.intro:after{content:"";position:absolute;inset:0;background:linear-gradient(120deg,#080808b8,#08080855,#080808a8)}

.intro-content{position:relative;z-index:2;text-align:center;padding:25px;animation:introIn 1.5s ease both}

.intro-brand{direction:ltr;font-size:clamp(30px,5vw,58px);font-weight:900;letter-spacing:2px;color:#f1d99d}

.intro-content p{font-size:clamp(17px,2.4vw,25px);margin:12px 0 28px}

.intro-actions{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}

.skip{background:#ffffff18;border:1px solid #ffffff70;color:white;padding:12px 22px;border-radius:7px}

@keyframes introIn{from{opacity:0;transform:translateY(25px)}to{opacity:1;transform:translateY(0)}}

.section{padding:85px 0}

.section-head{text-align:center;margin:0 auto 42px;max-width:720px}

.section-head .mini{color:var(--gold);font-weight:800;letter-spacing:1px}

.section-head h2{font-size:clamp(27px,4vw,39px);margin:7px 0}

.section-head h2 span{color:var(--gold)}

.section-head p{color:var(--muted);line-height:2;margin:0}

.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}

.card{background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;box-shadow:0 8px 25px #24201608;transition:.25s}

.card:hover{transform:translateY(-5px);box-shadow:0 14px 32px #24201612}

.card-body{padding:24px}

.card h3{margin:0 0 10px;font-size:20px}

.card p{margin:0;color:var(--muted);line-height:2}

.icon{width:55px;height:55px;border-radius:13px;background:#f7f0e1;color:var(--gold);display:grid;place-items:center;font-size:25px;margin-bottom:18px}

.about-layout{display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:center}

.about-photo{width:100%;height:390px;object-fit:cover;border-radius:16px;box-shadow:18px 18px 0 #eee3cc}

.about-copy{background:#fff;padding:32px;border:1px solid var(--line);border-radius:14px;line-height:2.1;color:#625e56}

.about-copy h2{color:var(--ink);margin-top:0}

.photo-card img{width:100%;height:230px;object-fit:cover;display:block}

.photo-card .card-body{padding:20px}


.china-gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px}
.gallery-item{position:relative;min-height:280px;border-radius:15px;overflow:hidden;background:#e9e1d2;box-shadow:0 12px 28px #201a0c12}
.gallery-item img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center;image-rendering:auto;backface-visibility:hidden;transition:transform .6s}
.gallery-item:hover img{transform:scale(1.06)}
.gallery-item:after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,#100e0bc9,transparent 65%)}
.gallery-caption{position:absolute;z-index:1;bottom:20px;right:22px;left:22px;color:white}
.gallery-caption h3{margin:0 0 5px;font-size:23px}
.gallery-caption p{margin:0;color:#f4eee2;line-height:1.8;font-size:14px}
.city-note{display:inline-block;margin-top:9px;padding:4px 10px;border:1px solid #e7c77e88;border-radius:30px;color:#f2d99e;font-size:12px}
@media(max-width:850px){.china-gallery{grid-template-columns:1fr 1fr}}
@media(max-width:600px){.china-gallery{grid-template-columns:1fr}.gallery-item{min-height:245px}}

.steps{counter-reset:step}

.step{position:relative}

.step-number{width:42px;height:42px;display:grid;place-items:center;background:var(--gold);color:#fff;border-radius:50%;font-weight:900;margin-bottom:16px}

.form-wrap{max-width:900px;margin:auto;background:white;border:1px solid var(--line);border-radius:16px;padding:35px;box-shadow:0 12px 35px #201a0c0a}

.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:17px}

.field{display:flex;flex-direction:column;gap:8px;margin-bottom:8px}

.field label{font-weight:800;font-size:14px}

.field input,.field select,.field textarea{border:1px solid #e4dfd5;border-radius:8px;padding:13px;background:#fff;outline:none;width:100%}

.field input:focus,.field select:focus,.field textarea:focus{border-color:var(--gold);box-shadow:0 0 0 3px #bd985018}

.field textarea{min-height:120px;resize:vertical}

.full{grid-column:1/-1}

.alert{padding:13px 16px;border-radius:8px;background:#fff3d8;color:#76591e;margin-bottom:18px}

.footer{background:#24221e;color:#fff;text-align:center;padding:42px 15px}

.footer .brand{display:inline-block}

.footer p{color:#c8c3b8;line-height:1.9}

.footer small{color:#aaa}

.admin-area{padding:40px 5%;min-height:75vh}

.admin-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;margin:25px 0}

.stat{background:#fff;padding:22px;border:1px solid var(--line);border-radius:12px}

.stat strong{font-size:30px;color:var(--gold);display:block}

.table-wrap{overflow:auto;background:#fff;border:1px solid var(--line);border-radius:12px}

table{width:100%;min-width:1050px;border-collapse:collapse}

th,td{padding:13px;border-bottom:1px solid #eee;text-align:center;font-size:13px;vertical-align:top}

th{background:#f4eddf}

td select{padding:7px;border:1px solid #ddd;border-radius:6px}

.login-box{max-width:430px;margin:90px auto;background:white;padding:32px;border-radius:14px;border:1px solid var(--line)}

.login-box h1{text-align:center}

.badge{display:inline-block;padding:5px 10px;border-radius:30px;background:#f6efdf;color:#88682e;font-size:12px;font-weight:800}

@media(max-width:850px){

 .navbar{height:auto;min-height:75px;flex-direction:column;padding:15px;gap:13px}

 .navlinks{justify-content:center;gap:12px}

 .grid{grid-template-columns:1fr}

 .about-layout{grid-template-columns:1fr}

 .about-photo{height:280px}

 .hero{height:560px}

}

@media(max-width:600px){

 .form-wrap{padding:20px}

 .form-grid{grid-template-columns:1fr}

 .full{grid-column:auto}

 .admin-stats{grid-template-columns:1fr}

 .section{padding:60px 0}

}

"""



BASE = """<!doctype html><html lang="ar" dir="rtl"><head>

<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">

<meta name="description" content="Travelt TO China - رحلات تجارية وسياحية وزيارات للأسواق والمعارض في الصين">

<title>{{title}} | Travelt TO China</title><style>""" + CSS + """</style></head><body>{% block body %}{% endblock %}</body></html>"""

app.jinja_loader = DictLoader({"base.html": BASE})





HOME = r"""

{% extends "base.html" %}{% block body %}

<div class="intro" id="intro">

  {% if video_exists %}<video autoplay muted loop playsinline id="introVideo" poster="{{ url_for('static', filename='china-1.jpg') }}"><source src="{{url_for('static',filename='plane.mp4')}}" type="video/mp4"></video>{% endif %}

  <div class="intro-content">

    <div class="eyebrow">YOUR JOURNEY BEGINS HERE</div>

    <div class="intro-brand">TRAVELT TO CHINA</div>

    <p>من هنا تبدأ رحلتك إلى الصين</p>

    <div class="intro-actions">

      <button type="button" class="btn" onclick="enterSite()">اكتشف رحلتك</button>

      <button type="button" class="skip" onclick="enterSite()">تخطي المقدمة</button>

    </div>

    {% if not video_exists %}<p style="font-size:12px;color:#eee">أضف فيديو الطائرة باسم static/plane.mp4 لتشغيل الفيديو في المقدمة</p>{% endif %}

  </div>

</div>



<nav class="navbar">

 <a class="brand" href="#home">Travelt TO China</a>

 <div class="navlinks">

  <a href="#home">الرئيسية</a><a href="#about">من نحن</a><a href="#services">خدماتنا</a>

  <a href="#china-cities">مدن الصين</a><a href="#visits">معرض الصور</a><a href="#how">كيف نعمل</a><a href="{{url_for('request_page')}}">طلب سفر</a>

 </div>

 <a class="btn" href="{{url_for('request_page')}}">قدّم طلبك</a>

</nav>



<header class="hero" id="home">

 {% if video_exists %}<video autoplay muted loop playsinline poster="{{ url_for('static', filename='china-1.jpg') }}"><source src="{{url_for('static',filename='plane.mp4')}}" type="video/mp4"></video>{% endif %}

 <div class="hero-content">

  <div class="eyebrow">TRAVEL • BUSINESS • DISCOVERY</div>

  <h1>رحلتك إلى الصين<br><span>تبدأ من هنا</span></h1>

  <p>نستقبل طلبات الرحلات التجارية والسياحية، وزيارات الأسواق التجارية والمعارض في الصين، ونسهّل عليك إرسال تفاصيل رحلتك ومتابعة طلبك.</p>

  <a class="btn" href="{{url_for('request_page')}}">ابدأ طلب السفر</a>

 </div>

</header>



<section class="section" id="about"><div class="container about-layout">

 <img class="about-photo" src="{{url_for('static',filename='china-1.jpg')}}" alt="مشهد من الصين" onerror="this.onerror=null;this.classList.add('image-fallback');this.src='data:image/svg+xml;charset=UTF-8,'+encodeURIComponent('<svg xmlns=**\'**&#x68;ttp://www.w3.org/2000/sv&#x67;**\'** viewBox=**\'**&#x30; 0 800 39&#x30;**\'**><rect width=**\'**&#x38;0&#x30;**\'** height=**\'**&#x33;9&#x30;**\'** fill=**\'**#f2e8d1\'/><text x=\'50%\' y=\'50%\' dominant-baseline=\'middle\' text-anchor=\'middle\' font-size=\'52\' fill=\'#7d5a20\' font-family=\'Arial, sans-serif\'>Travelt TO China</text></svg>');">

 <div class="about-copy"><div class="eyebrow">ABOUT US</div><h2>من نحن؟</h2>

 <p>Travelt TO China منصة لاستقبال وتنظيم طلبات الراغبين بالسفر إلى الصين، سواء لأغراض التجارة والأعمال أو السياحة أو زيارة الأسواق والمعارض.</p>

 <p>نهدف إلى جعل تقديم طلب الرحلة واضحاً وسهلاً، من خلال نموذج يجمع معلوماتك الأساسية وتفاصيل الزيارة، لتتم مراجعة الطلب والتواصل معك بشأن الخطوات التالية.</p></div>

</div></section>



<section class="section" id="services" style="background:#fff"><div class="container">

 <div class="section-head"><div class="mini">OUR SERVICES</div><h2>خدمات <span>Travelt TO China</span></h2><p>خيارات سفر متنوعة إلى الصين حسب هدف رحلتك</p></div>

 <div class="grid">

  <article class="card"><div class="card-body"><div class="icon">✈</div><h3>الرحلات التجارية</h3><p>رحلات مخصصة للتجار وأصحاب الأعمال الراغبين في استكشاف فرص التجارة والتعامل مع الموردين في الصين.</p></div></article>

  <article class="card"><div class="card-body"><div class="icon">🏯</div><h3>الرحلات السياحية</h3><p>رحلات لاكتشاف المدن الصينية ومعالمها وتجاربها الثقافية والسياحية.</p></div></article>

  <article class="card"><div class="card-body"><div class="icon">🛍</div><h3>زيارة الأسواق التجارية</h3><p>زيارات للأسواق ومراكز الجملة للتعرف على المنتجات ومقارنة الخيارات التجارية.</p></div></article>

  <article class="card"><div class="card-body"><div class="icon">🏢</div><h3>زيارة المعارض</h3><p>تنظيم طلبات زيارة المعارض التجارية والتعرف على المنتجات والشركات المشاركة.</p></div></article>

  <article class="card"><div class="card-body"><div class="icon">🧭</div><h3>تخطيط الزيارة</h3><p>توضيح هدف الرحلة والمدينة والمدة المتوقعة حتى تتم مراجعة احتياجاتك بصورة أفضل.</p></div></article>

  <article class="card"><div class="card-body"><div class="icon">📋</div><h3>استقبال الطلبات</h3><p>إرسال بيانات الرحلة من الموقع ومتابعة حالة الطلب من خلال فريق الإدارة.</p></div></article>

 </div>

</div></section>




<section class="section" id="china-cities" style="background:#fff">
 <div class="container">
  <div class="section-head">
   <div class="mini">CHINA CITY GUIDE</div>
   <h2>جولة بين أشهر <span>المدن الصينية</span></h2>
   <p>تعرّف على وجهات تجمع بين التجارة والأعمال والثقافة والسياحة.</p>
  </div>
  <div class="china-gallery">
   <article class="gallery-item">
    <img loading="lazy" src="https://images.unsplash.com/photo-1537531383496-f4749b8032cf?auto=format&fit=crop&w=1600&q=90&fm=jpg" alt="أفق مدينة شنغهاي">
    <div class="gallery-caption"><h3>شنغهاي – Shanghai</h3><p>مدينة عصرية ومركز مهم للأعمال والتجارة والمعالم الحضرية.</p><span class="city-note">الأعمال والمدينة الحديثة</span></div>
   </article>
   <article class="gallery-item">
    <img loading="lazy" src="https://images.unsplash.com/photo-1508804185872-d7badad00f7d?auto=format&fit=crop&w=1600&q=90&fm=jpg" alt="سور الصين العظيم">
    <div class="gallery-caption"><h3>بكين – Beijing</h3><p>العاصمة الصينية، وتضم معالم تاريخية وثقافية شهيرة.</p><span class="city-note">التاريخ والثقافة</span></div>
   </article>
   <article class="gallery-item">
    <img loading="lazy" src="{{url_for('static',filename='china-3.jpg')}}" alt="منظر حضري لمدن الصين">
    <div class="gallery-caption"><h3>قوانغتشو – Guangzhou</h3><p>وجهة معروفة بالمعارض التجارية والأسواق وتنوع المنتجات.</p><span class="city-note">المعارض والتجارة</span></div>
   </article>
   <article class="gallery-item">
    <img loading="lazy" src="https://images.unsplash.com/photo-1547981609-4b6bfe67ca0b?auto=format&fit=crop&w=1600&q=90&fm=jpg" alt="فوانيس صينية تقليدية">
    <div class="gallery-caption"><h3>ييوو – Yiwu</h3><p>وجهة يقصدها التجار للتعرّف على أسواق الجملة والمنتجات.</p><span class="city-note">أسواق الجملة</span></div>
   </article>
   <article class="gallery-item">
    <img loading="lazy" src="https://images.unsplash.com/photo-1536599018102-9f803c140fc1?auto=format&fit=crop&w=1600&q=90&fm=jpg" alt="منظر ليلي لمدينة صينية">
    <div class="gallery-caption"><h3>شنتشن – Shenzhen</h3><p>مدينة حديثة تشتهر بالتقنية والابتكار ومراكز الأعمال.</p><span class="city-note">التقنية والأعمال</span></div>
   </article>
   <article class="gallery-item">
    <img loading="lazy" src="https://images.unsplash.com/photo-1474181487882-5abf3f0ba6c2?auto=format&fit=crop&w=1600&q=90&fm=jpg" alt="منظر طبيعي صيني">
    <div class="gallery-caption"><h3>هانغتشو – Hangzhou</h3><p>مدينة ذات طبيعة جميلة وبحيرات وحدائق وتجارب سياحية.</p><span class="city-note">السياحة والطبيعة</span></div>
   </article>
  </div>
 </div>
</section>

<section class="section" id="visits"><div class="container">

 <div class="section-head"><div class="mini">DISCOVER CHINA</div><h2>اكتشف <span>الصين</span></h2><p>صور وأماكن ملهمة لرحلتك. تأكد من تفاصيل المدينة والمعالم قبل اعتماد برنامج الزيارة.</p></div>

 <div class="grid">

  <article class="card photo-card"><img src="{{url_for('static',filename='china-1.jpg')}}" alt="صورة الصين الأولى" onerror="this.onerror=null;this.classList.add('image-fallback');this.src='data:image/svg+xml;charset=UTF-8,'+encodeURIComponent('<svg xmlns=**\'**&#x68;ttp://www.w3.org/2000/sv&#x67;**\'** viewBox=**\'**&#x30; 0 800 23&#x30;**\'**><rect width=**\'**&#x38;0&#x30;**\'** height=**\'**&#x32;3&#x30;**\'** fill=**\'**#f0e1bd\'/><text x=\'50%\' y=\'50%\' dominant-baseline=\'middle\' text-anchor=\'middle\' font-size=\'36\' fill=\'#6a4c18\' font-family=\'Arial, sans-serif\'>China</text></svg>');"><div class="card-body"><h3>مشاهد المدن الصينية</h3><p>استمتع بالتعرف على المدن الصينية ومناطقها الحديثة ومعالمها.</p></div></article>

  <article class="card photo-card"><img src="{{url_for('static',filename='china-2.jpg')}}" alt="صورة الصين الثانية" onerror="this.onerror=null;this.classList.add('image-fallback');this.src='data:image/svg+xml;charset=UTF-8,'+encodeURIComponent('<svg xmlns=**\'**&#x68;ttp://www.w3.org/2000/sv&#x67;**\'** viewBox=**\'**&#x30; 0 800 23&#x30;**\'**><rect width=**\'**&#x38;0&#x30;**\'** height=**\'**&#x32;3&#x30;**\'** fill=**\'**#dfeef9\'/><text x=\'50%\' y=\'50%\' dominant-baseline=\'middle\' text-anchor=\'middle\' font-size=\'36\' fill=\'#1d4a66\' font-family=\'Arial, sans-serif\'>City Night</text></svg>');"><div class="card-body"><h3>المدن والحياة الليلية</h3><p>اكتشف الأجواء الحضرية والأسواق والمناطق الحيوية في المدن الصينية.</p></div></article>

  <article class="card photo-card"><img src="{{url_for('static',filename='china-3.jpg')}}" alt="صورة الصين الثالثة" onerror="this.onerror=null;this.classList.add('image-fallback');this.src='data:image/svg+xml;charset=UTF-8,'+encodeURIComponent('<svg xmlns=**\'**&#x68;ttp://www.w3.org/2000/sv&#x67;**\'** viewBox=**\'**&#x30; 0 800 23&#x30;**\'**><rect width=**\'**&#x38;0&#x30;**\'** height=**\'**&#x32;3&#x30;**\'** fill=**\'**#efe6d8\'/><text x=\'50%\' y=\'50%\' dominant-baseline=\'middle\' text-anchor=\'middle\' font-size=\'36\' fill=\'#62421a\' font-family=\'Arial, sans-serif\'>Explore China</text></svg>');"><div class="card-body"><h3>وجهات متنوعة</h3><p>تعرّف على خيارات الزيارة التي تناسب اهتماماتك السياحية أو التجارية.</p></div></article>

 </div>

</div></section>



<section class="section" id="how" style="background:#fff"><div class="container">

 <div class="section-head"><div class="mini">HOW IT WORKS</div><h2>كيف يعمل <span>الموقع؟</span></h2><p>ثلاث خطوات بسيطة لإرسال طلب السفر</p></div>

 <div class="grid steps">

  <article class="card"><div class="card-body step"><div class="step-number">1</div><h3>أرسل طلبك</h3><p>أدخل معلوماتك، وحدد نوع الرحلة والوجهة والتاريخ وعدد المسافرين.</p></div></article>

  <article class="card"><div class="card-body step"><div class="step-number">2</div><h3>مراجعة الطلب</h3><p>يتم حفظ طلبك في نظام الموقع ليتمكن فريق الإدارة من مراجعته.</p></div></article>

  <article class="card"><div class="card-body step"><div class="step-number">3</div><h3>متابعة التفاصيل</h3><p>تتواصل معك الشركة باستخدام بيانات التواصل التي قدمتها لمناقشة التفاصيل.</p></div></article>

 </div>

</div></section>



<section class="section" id="request"><div class="container">

 <div class="section-head"><div class="mini">TRAVEL REQUEST</div><h2>قدّم طلب <span>رحلتك</span></h2><p>املأ البيانات التالية وسنراجع طلبك</p></div>

 <div class="form-wrap">

 {% with messages=get_flashed_messages() %}{% for m in messages %}<div class="alert">{{m}}</div>{% endfor %}{% endwith %}

 <form method="post" action="{{url_for('submit_request')}}">

 <input type="hidden" name="csrf_token" value="{{csrf_token}}">

 <div class="form-grid">

  <div class="field"><label>الاسم الكامل *</label><input name="full_name" maxlength="100" required placeholder="اكتب اسمك الكامل"></div>

  <div class="field"><label>رقم الهاتف *</label><input name="phone" maxlength="25" required placeholder="رقم للتواصل معك"></div>

  <div class="field"><label>البريد الإلكتروني</label><input type="email" name="email" maxlength="120" placeholder="اختياري"></div>

  <div class="field"><label>نوع الرحلة *</label><select name="trip_type" required><option value="">اختر نوع الرحلة</option><option>رحلة تجارية</option><option>رحلة سياحية</option><option>زيارة أسواق تجارية</option><option>زيارة معارض</option><option>أخرى</option></select></div>

  <div class="field"><label>المدينة أو الوجهة المطلوبة</label><input name="destination" maxlength="100" placeholder="مثال: شنغهاي، ييوو، قوانغتشو"></div>

  <div class="field"><label>تاريخ السفر المتوقع</label><input type="date" name="travel_date" min="{{today}}"></div>

  <div class="field"><label>عدد المسافرين *</label><input type="number" name="travelers" min="1" max="50" value="1" required></div>

  <div class="field"><label>الميزانية المتوقعة</label><select name="budget"><option value="">لم أحدد بعد</option><option>أقل من 500 دينار</option><option>500 - 1000 دينار</option><option>1000 - 2000 دينار</option><option>أكثر من 2000 دينار</option></select></div>

  <div class="field full"><label>تفاصيل إضافية عن الرحلة</label><textarea name="notes" maxlength="2000" placeholder="اكتب ما تريد زيارته أو أي تفاصيل مهمة..."></textarea></div>

 </div>

 <button class="btn" style="width:100%;font-size:16px">إرسال طلب السفر</button>

 </form>

 </div>

</div></section>



<footer class="footer"><div class="brand">Travelt TO China</div><p>رحلتك إلى الصين تبدأ من هنا</p><small>© 2026 Travelt TO China — جميع الحقوق محفوظة</small></footer>



<script>

function enableIntroAudio(){
  const introVideo = document.getElementById('introVideo');
  if (!introVideo) return;

  introVideo.muted = false;
  introVideo.volume = 0.6;
  introVideo.play().catch(() => {});
}

function enterSite(){
 const intro=document.getElementById('intro');
 if(!intro)return;

 const introVideo = document.getElementById('introVideo');
 if (introVideo) {
   introVideo.muted = false;
   introVideo.volume = 0.6;
   introVideo.play().catch(() => {});
 }

 intro.classList.add('hidden');
 try{sessionStorage.setItem('travelt_intro_seen','yes');}catch(e){}
}

window.addEventListener('load',()=>{
 const intro=document.getElementById('intro');
 if(!intro)return;

 const introVideo = document.getElementById('introVideo');
 if (introVideo) {
   introVideo.muted = true;
 }

 try{
   if(sessionStorage.getItem('travelt_intro_seen')==='yes'){
     intro.classList.add('hidden');
   }
 }catch(e){}
});

['pointerdown','keydown'].forEach((eventName)=>{
 document.addEventListener(eventName, enableIntroAudio, {once:true});
});

</script>

{% endblock %}

"""




REQUEST_PAGE = r"""
{% extends "base.html" %}{% block body %}
<nav class="navbar">
  <a class="brand" href="{{url_for('home')}}">Travelt TO China</a>
  <div class="navlinks">
    <a href="{{url_for('home')}}">الرئيسية</a>
    <a href="{{url_for('admin_login')}}">دخول الإدارة</a>
  </div>
</nav>
<section class="section">
  <div class="container">
    <div class="section-head">
      <div class="mini">TRAVEL REQUEST</div>
      <h2>استقبال <span>طلبات السفر</span></h2>
      <p>أرسل تفاصيل رحلتك إلى الصين وسنراجع طلبك ونتواصل معك.</p>
    </div>
    <div class="form-wrap">
      {% with messages=get_flashed_messages() %}
        {% for m in messages %}<div class="alert">{{m}}</div>{% endfor %}
      {% endwith %}
      <form method="post" action="{{url_for('submit_request')}}">
        <input type="hidden" name="csrf_token" value="{{csrf_token}}">
        <div class="form-grid">
          <div class="field"><label>الاسم الكامل *</label><input name="full_name" maxlength="100" required placeholder="اكتب اسمك الكامل"></div>
          <div class="field"><label>رقم الهاتف *</label><input name="phone" maxlength="25" required placeholder="رقم للتواصل معك"></div>
          <div class="field"><label>البريد الإلكتروني</label><input type="email" name="email" maxlength="120" placeholder="اختياري"></div>
          <div class="field"><label>نوع الرحلة *</label><select name="trip_type" required><option value="">اختر نوع الرحلة</option><option>رحلة تجارية</option><option>رحلة سياحية</option><option>زيارة أسواق تجارية</option><option>زيارة معارض</option><option>أخرى</option></select></div>
          <div class="field"><label>المدينة أو الوجهة المطلوبة</label><input name="destination" maxlength="100" placeholder="مثال: شنغهاي، ييوو، قوانغتشو"></div>
          <div class="field"><label>تاريخ السفر المتوقع</label><input type="date" name="travel_date" min="{{today}}"></div>
          <div class="field"><label>عدد المسافرين *</label><input type="number" name="travelers" min="1" max="50" value="1" required></div>
          <div class="field"><label>الميزانية المتوقعة</label><select name="budget"><option value="">لم أحدد بعد</option><option>أقل من 500 دينار</option><option>500 - 1000 دينار</option><option>1000 - 2000 دينار</option><option>أكثر من 2000 دينار</option></select></div>
          <div class="field full"><label>تفاصيل إضافية عن الرحلة</label><textarea name="notes" maxlength="2000" placeholder="اكتب ما تريد زيارته أو أي تفاصيل مهمة..."></textarea></div>
        </div>
        <button class="btn" style="width:100%;font-size:16px">إرسال طلب السفر</button>
      </form>
    </div>
  </div>
</section>
<footer class="footer"><div class="brand">Travelt TO China</div><p>رحلتك إلى الصين تبدأ من هنا</p><small>© 2026 Travelt TO China — جميع الحقوق محفوظة</small></footer>
{% endblock %}
"""


SUCCESS = r"""

{% extends "base.html" %}{% block body %}

<div class="login-box" style="text-align:center">

 <div style="font-size:55px;color:#bd9850">✓</div>

 <h1>تم استلام طلبك بنجاح</h1>

 <p style="line-height:2;color:#777">شكراً لاهتمامك بـ Travelt TO China. تم تسجيل طلبك، وسيتم التواصل معك عبر بيانات الاتصال التي أدخلتها لمتابعة التفاصيل.</p>

 <p><span class="badge">رقم الطلب: {{request_id}}</span></p>

 <a class="btn" href="{{url_for('home')}}">العودة إلى الموقع</a>

</div>

{% endblock %}

"""



LOGIN = r"""

{% extends "base.html" %}{% block body %}

<div class="login-box">

 <h1>لوحة الإدارة</h1>

 {% with messages=get_flashed_messages() %}{% for m in messages %}<div class="alert">{{m}}</div>{% endfor %}{% endwith %}

 <form method="post">

  <input type="hidden" name="csrf_token" value="{{csrf_token}}">

  <div class="field"><label>اسم المستخدم</label><input name="username" required autocomplete="username"></div>

  <div class="field"><label>كلمة المرور</label><input type="password" name="password" required autocomplete="current-password"></div>

  <button class="btn" style="width:100%">تسجيل الدخول</button>

 </form>

</div>

{% endblock %}

"""



DASHBOARD = r"""

{% extends "base.html" %}{% block body %}

<nav class="navbar"><a class="brand" href="{{url_for('home')}}">Travelt TO China</a><div class="navlinks"><a href="{{url_for('home')}}">عرض الموقع</a><a href="{{url_for('logout')}}">تسجيل الخروج</a></div></nav>

<div class="admin-area">

 <h1>إدارة طلبات السفر</h1><p style="color:#777">يمكنك مراجعة الطلبات وتحديث حالتها من هنا.</p>

 <div class="admin-stats">

  <div class="stat"><strong>{{total}}</strong>إجمالي الطلبات</div>

  <div class="stat"><strong>{{new_count}}</strong>طلبات جديدة</div>

  <div class="stat"><strong>{{done_count}}</strong>طلبات مكتملة</div>

 </div>

 <div class="table-wrap"><table>

 <tr><th>رقم</th><th>الاسم</th><th>الهاتف</th><th>البريد</th><th>نوع الرحلة</th><th>الوجهة</th><th>التاريخ</th><th>المسافرون</th><th>الميزانية</th><th>التفاصيل</th><th>الحالة</th><th>تحديث</th></tr>

 {% for r in rows %}

 <tr>

 <td>{{r.id}}</td><td>{{r.full_name}}</td><td>{{r.phone}}</td><td>{{r.email or '-'}}</td><td>{{r.trip_type}}</td><td>{{r.destination or '-'}}</td><td>{{r.travel_date or '-'}}</td><td>{{r.travelers}}</td><td>{{r.budget or '-'}}</td><td style="max-width:220px;white-space:pre-wrap">{{r.notes or '-'}}</td><td><span class="badge">{{r.status}}</span></td>

 <td><form method="post" action="{{url_for('update_request',request_id=r.id)}}">

 <input type="hidden" name="csrf_token" value="{{csrf_token}}">

 <select name="status">{% for s in statuses %}<option value="{{s}}" {% if r.status==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select><button class="btn" style="padding:7px 12px;margin-top:5px">حفظ</button>

 </form></td>

 </tr>

 {% else %}<tr><td colspan="12">لا توجد طلبات حتى الآن.</td></tr>{% endfor %}

 </table></div>

</div>

{% endblock %}

"""





@app.route("/")

def home():

    return render_page(HOME, "الرئيسية", today=date.today().isoformat())





@app.route("/request")
def request_page():
    return render_page(REQUEST_PAGE, "استقبال طلبات السفر", today=date.today().isoformat())


@app.route("/submit", methods=["POST"])

def submit_request():

    verify_csrf()

    full_name = clean(request.form.get("full_name"), 100)

    phone = clean(request.form.get("phone"), 25)

    email = clean(request.form.get("email"), 120)

    trip_type = clean(request.form.get("trip_type"), 80)

    destination = clean(request.form.get("destination"), 100)

    travel_date = clean(request.form.get("travel_date"), 10)

    budget = clean(request.form.get("budget"), 80)

    notes = clean(request.form.get("notes"), 2000)



    try:

        travelers = int(request.form.get("travelers", "1"))

    except ValueError:

        travelers = 0



    if not full_name or not phone or not trip_type or travelers < 1 or travelers > 50:

        flash("يرجى التأكد من الاسم ورقم الهاتف ونوع الرحلة وعدد المسافرين.")

        return redirect(url_for("request_page"))



    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):

        flash("صيغة البريد الإلكتروني غير صحيحة.")

        return redirect(url_for("request_page"))



    if travel_date:

        try:

            parsed = datetime.strptime(travel_date, "%Y-%m-%d").date()

            if parsed < date.today():

                flash("يرجى اختيار تاريخ اليوم أو تاريخ مستقبلي.")

                return redirect(url_for("request_page"))

        except ValueError:

            abort(400)



    with connect_db() as conn:

        cur = conn.execute("""

            INSERT INTO travel_requests

            (full_name,phone,email,trip_type,destination,travel_date,travelers,budget,notes,status,created_at)

            VALUES (?,?,?,?,?,?,?,?,?,?,?)

        """, (

            full_name, phone, email, trip_type, (destination or "لم يتم التحديد"), travel_date,

            travelers, budget, notes, "جديد", datetime.now().strftime("%Y-%m-%d %H:%M")

        ))

        request_id = cur.lastrowid



    return render_page(SUCCESS, "تم استلام الطلب", request_id=request_id)





@app.route("/admin/login", methods=["GET", "POST"])

def admin_login():

    if session.get("is_admin") is True:

        return redirect(url_for("dashboard"))



    if request.method == "POST":

        verify_csrf()

        username = request.form.get("username", "")

        password = request.form.get("password", "")

        if hmac.compare_digest(username, ADMIN_USERNAME) and hmac.compare_digest(password, ADMIN_PASSWORD):

            session.clear()

            session["is_admin"] = True

            session["csrf_token"] = secrets.token_urlsafe(32)

            return redirect(url_for("dashboard"))

        flash("اسم المستخدم أو كلمة المرور غير صحيحة.")



    return render_page(LOGIN, "دخول الإدارة")





@app.route("/admin")

@admin_only

def dashboard():

    with connect_db() as conn:

        rows = conn.execute("SELECT * FROM travel_requests ORDER BY id DESC").fetchall()

    total = len(rows)

    new_count = sum(1 for r in rows if r["status"] == "جديد")

    done_count = sum(1 for r in rows if r["status"] == "مكتمل")

    return render_page(

        DASHBOARD, "لوحة الإدارة", rows=rows, total=total,

        new_count=new_count, done_count=done_count,

        statuses=["جديد", "قيد المراجعة", "تم التواصل", "مقبول", "مرفوض", "مكتمل"]

    )





@app.route("/admin/update/<int:request_id>", methods=["POST"])

@admin_only

def update_request(request_id):

    verify_csrf()

    status = request.form.get("status", "")

    allowed = ["جديد", "قيد المراجعة", "تم التواصل", "مقبول", "مرفوض", "مكتمل"]

    if status not in allowed:

        abort(400)

    with connect_db() as conn:

        conn.execute("UPDATE travel_requests SET status=? WHERE id=?", (status, request_id))

    flash("تم تحديث حالة الطلب.")

    return redirect(url_for("dashboard"))





@app.route("/admin/logout")

def logout():

    session.clear()

    return redirect(url_for("home"))





if __name__ == "__main__":

    app.run(host="127.0.0.1", port=5000, debug=False)

