"""
Frappe LMS demo seeder — teacher/student workflow.

Creates:
  - 1 teacher (Course Creator role)
  - 3 students (LMS Student role) with passwords
  - 5 categories, 5 courses (2 paid, 3 free) with chapters, lessons, quizzes
  - LMS Payments (course purchases + batch subscription)
  - 15 enrollments with progress + per-lesson progress rows
  - 1 paid batch with roster
  - Certificates for completed courses
  - Course reviews

Run inside the backend container:
  cd /home/frappe/frappe-bench
  env/bin/python /tmp/seed_lms_demo.py
"""

import json
import os
import shutil
import frappe
from frappe.utils import today, add_days

BENCH = "/home/frappe/frappe-bench"
SITE = "localhost"
FILES_DIR = os.path.join(BENCH, "sites", SITE, "public", "files")
IMG_SRC_DIR = os.path.join(BENCH, "apps", "lms", ".github")

# NOTE: run with cwd = <bench>/sites  (bench convention; logger paths are relative)
frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

RESULTS = {"users": [], "categories": [], "courses": [], "payments": [],
           "enrollments": [], "batch": None, "certificates": [], "reviews": [],
           "progress_rows": 0, "errors": []}


def log(msg):
    print(msg)


def save(doc):
    return doc.insert(ignore_permissions=True)


# ---------------------------------------------------------------- users

TEACHER = {
    "email": "rachel.advisor@lms.demo",
    "first": "Rachel",
    "last": "Adams",
    "password": "Ment0r!Secure#99",
    "roles": ["Course Creator"],
    "bio_title": "Lead Instructor",
}

STUDENTS = [
    {"email": "arjun.mehta@lms.demo", "first": "Arjun", "last": "Mehta",
     "password": "Arjun!Learns#25", "roles": ["LMS Student"]},
    {"email": "priya.shah@lms.demo", "first": "Priya", "last": "Shah",
     "password": "Priya!Courses#25", "roles": ["LMS Student"]},
    {"email": "rohan.gupta@lms.demo", "first": "Rohan", "last": "Gupta",
     "password": "Rohan!Studyy#25", "roles": ["LMS Student"]},
]


def upsert_user(u):
    email = u["email"]
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
        log(f"  user exists: {email}")
    else:
        user = frappe.new_doc("User")
        user.update({
            "email": email,
            "first_name": u["first"],
            "last_name": u["last"],
            "full_name": f"{u['first']} {u['last']}",
            "user_type": "Website User",
            "enabled": 1,
            "send_welcome_email": 0,
            "mute_sounds": 1,
        })
        for r in u["roles"]:
            user.append("roles", {"role": r})
        save(user)
        log(f"  created user: {email}")
    # ensure roles
    have = {r.role for r in user.roles}
    changed = False
    for r in u["roles"]:
        if r not in have:
            user.append("roles", {"role": r})
            changed = True
    if changed:
        user.save(ignore_permissions=True)
    # set password
    try:
        from frappe.utils.password import update_password
        update_password(email, u["password"])
    except Exception as e:
        RESULTS["errors"].append(f"password {email}: {e}")
    return user.name


# ---------------------------------------------------------------- helpers

def ensure_category(name):
    if frappe.db.exists("LMS Category", name):
        return name
    doc = frappe.get_doc({"doctype": "LMS Category", "category": name})
    save(doc)
    RESULTS["categories"].append(doc.name)
    log(f"  category: {doc.name}")
    return doc.name


def ensure_source(name):
    if frappe.db.exists("LMS Source", name):
        return name
    doc = frappe.get_doc({"doctype": "LMS Source", "source": name})
    save(doc)
    return doc.name


def prepare_images():
    os.makedirs(FILES_DIR, exist_ok=True)
    imgs = ["lms-logo.png", "hero.png", "batch.png", "quiz.png", "certificate.png"]
    out = []
    for i, src in enumerate(imgs):
        dst_name = f"seed-course-{i + 1}.png"
        dst = os.path.join(FILES_DIR, dst_name)
        s = os.path.join(IMG_SRC_DIR, src)
        if os.path.exists(s):
            shutil.copyfile(s, dst)
        out.append(f"/files/{dst_name}")
    return out


def make_question(q):
    """q: dict with q text, options list, correct index, explanation."""
    doc = frappe.new_doc("LMS Question")
    doc.question = f"<p>{q['q']}</p>"
    doc.type = "Choices"
    for i, opt in enumerate(q["options"], start=1):
        doc.set(f"option_{i}", opt)
        doc.set(f"is_correct_{i}", 1 if i - 1 == q["correct"] else 0)
        doc.set(f"explanation_{i}", q.get("explanation", ""))
    save(doc)
    return doc.name


def make_quiz(title, course, lesson, spec):
    quiz = frappe.new_doc("LMS Quiz")
    quiz.title = title
    quiz.course = course
    quiz.lesson = lesson
    quiz.passing_percentage = spec.get("passing", 50)
    quiz.max_attempts = spec.get("max_attempts", 3)
    quiz.show_answers = 1
    quiz.show_submission_history = 1
    total = 0
    for q in spec["questions"]:
        qname = make_question(q)
        marks = q.get("marks", 2)
        total += marks
        quiz.append("questions", {"question": qname, "marks": marks, "type": "Choices"})
    quiz.total_marks = total
    save(quiz)
    # link quiz to lesson
    lesson_doc = frappe.get_doc("Course Lesson", lesson)
    lesson_doc.quiz_id = quiz.name
    lesson_doc.save(ignore_permissions=True)
    return quiz.name


def repair_course_structure(cname):
    """Ensure course.chapters and chapter.lessons child tables reference all
    existing Course Chapter / Course Lesson docs. Safe to re-run."""
    chapters = frappe.get_all(
        "Course Chapter", filters={"course": cname},
        fields=["name"], order_by="creation",
    )
    # --- course -> chapters ---
    course = frappe.get_doc("LMS Course", cname)
    have = {r.chapter for r in course.chapters}
    added = False
    for ch in chapters:
        if ch.name not in have:
            course.append("chapters", {"chapter": ch.name})
            added = True
    if added:
        course.save(ignore_permissions=True)
        log(f"  linked {len(chapters)} chapters -> {cname}")

    # --- chapter -> lessons ---
    for ch in chapters:
        lessons = frappe.get_all(
            "Course Lesson", filters={"chapter": ch.name},
            fields=["name"], order_by="creation",
        )
        ch_doc = frappe.get_doc("Course Chapter", ch.name)
        have_l = {r.lesson for r in ch_doc.lessons}
        added_l = False
        for les in lessons:
            if les.name not in have_l:
                ch_doc.append("lessons", {"lesson": les.name})
                added_l = True
        if added_l:
            ch_doc.save(ignore_permissions=True)


# ---------------------------------------------------------------- courses

# (title, category, price_usd|None, featured, certify, tags, intro, desc_html,
#  chapters=[(title, [(lesson_title, body_md, youtube|None, quiz_spec|None), ...])])

COURSES = [
    {
        "title": "Python Programming Fundamentals",
        "category": "Programming",
        "price": None,
        "featured": 1,
        "certify": 1,
        "expiry": 365,
        "tags": "python, programming, beginner, coding",
        "intro": "Learn Python from zero — syntax, data structures, OOP and real projects.",
        "desc": "<p>A complete beginner-friendly course that takes you from installing Python to building real programs. Covers variables, control flow, functions, data structures, file handling, OOP and a capstone project.</p>",
        "chapters": [
            ("Getting Started with Python", [
                ("Installing Python & Your First Program",
                 "## Setup\n\nInstall Python 3.11+ from python.org. Verify with `python --version`.\n\n## Hello World\n\n```python\nprint(\"Hello, world!\")\n```\n\n## Variables\n\n```python\nname = \"Asha\"\nage = 25\nprint(name, age)\n```",
                 "dQw4w9WgXcQ",
                 {"questions": [
                     {"q": "Which command prints output in Python?", "options": ["echo", "print()", "console.log", "write"], "correct": 1, "explanation": "print() is Python's built-in output function."},
                     {"q": "What is a variable?", "options": ["A loop", "A named storage location", "A function", "A class"], "correct": 1, "explanation": "Variables store data values."},
                     {"q": "How do you create a comment?", "options": ["// comment", "# comment", "<!-- comment -->", "/* comment */"], "correct": 1, "explanation": "Python uses # for single-line comments."},
                 ]}),
                ("Variables, Data Types & Operators",
                 "## Core types\n\n- `int`, `float` — numbers\n- `str` — text\n- `bool` — True/False\n- `list`, `dict`, `set`, `tuple` — collections\n\n## Operators\n\nArithmetic `+ - * / // % **`, comparison `== != < >`, logical `and or not`.",
                 None, None),
                ("Conditionals & Loops",
                 "## if / elif / else\n\n```python\nif age >= 18:\n    print(\"Adult\")\nelse:\n    print(\"Minor\")\n```\n\n## Loops\n\n`for` iterates sequences; `while` runs while a condition holds. Use `break` and `continue` to control flow.",
                 None,
                 {"questions": [
                     {"q": "Which keyword exits a loop early?", "options": ["stop", "break", "exit", "return"], "correct": 1, "explanation": "break terminates the nearest enclosing loop."},
                     {"q": "What does range(3) produce?", "options": ["[1,2,3]", "[0,1,2]", "[0,1,2,3]", "3"], "correct": 1, "explanation": "range stops before the stop value."},
                 ]}),
            ]),
            ("Core Language Features", [
                ("Functions & Modules",
                 "## Defining functions\n\n```python\ndef greet(name):\n    return f\"Hello {name}\"\n```\n\n## Modules\n\n`import math`, `from os import path`. Standard library covers most needs.",
                 None, None),
                ("Data Structures Deep Dive",
                 "## Lists\n\nOrdered, mutable. `append`, `pop`, slicing `a[1:3]`.\n\n## Dictionaries\n\nKey-value pairs. `d[\"key\"]`, `.get()`, `.items()`.\n\n## Sets\n\nUnique unordered items — great for deduplication.",
                 None, None),
                ("File Handling & Exceptions",
                 "## Reading files\n\n```python\nwith open(\"data.txt\") as f:\n    text = f.read()\n```\n\n## try / except\n\n```python\ntry:\n    x = int(input())\nexcept ValueError:\n    print(\"Not a number\")\n```",
                 None, None),
            ]),
            ("Object-Oriented Programming & Projects", [
                ("Classes & Objects",
                 "## Classes\n\n```python\nclass Student:\n    def __init__(self, name):\n        self.name = name\n\n    def greet(self):\n        return f\"Hi {self.name}\"\n```\n\nEncapsulation, inheritance and polymorphism in practice.",
                 None, None),
                ("Capstone: Build a CLI Task Manager",
                 "Combine everything: file I/O, classes, exceptions. Store tasks in JSON, support add/list/done commands.\n\nThis lesson includes instructor notes and a downloadable starter template.",
                 None,
                 {"questions": [
                     {"q": "What does __init__ do?", "options": ["Deletes an object", "Initializes a new instance", "Imports a module", "Loops forever"], "correct": 1, "explanation": "__init__ is the constructor run on instantiation."},
                     {"q": "Which structure stores key-value pairs?", "options": ["list", "set", "dict", "tuple"], "correct": 2, "explanation": "dict maps keys to values."},
                     {"q": "What does 'with open(...)' guarantee?", "options": ["Faster IO", "File is closed automatically", "Encryption", "Appending only"], "correct": 1, "explanation": "The context manager closes the file on exit."},
                 ]}),
            ]),
        ],
    },
    {
        "title": "Data Analysis with Pandas & NumPy",
        "category": "Data Science",
        "price": 49,
        "featured": 1,
        "certify": 0,
        "expiry": 0,
        "tags": "python, pandas, numpy, data-analysis, statistics",
        "intro": "Turn raw CSVs into insights — cleaning, wrangling, visualization and stats.",
        "desc": "<p>Hands-on data analysis course using pandas and NumPy. You will clean messy datasets, engineer features, run statistical tests and build publication-quality charts.</p>",
        "chapters": [
            ("Data Wrangling Foundations", [
                ("Reading & Exploring Data",
                 "## Loading data\n\n```python\nimport pandas as pd\ndf = pd.read_csv(\"sales.csv\")\ndf.head()\ndf.info()\n```\n\n## First look\n\n`shape`, `dtypes`, `describe()`, `value_counts()`.",
                 None,
                 {"questions": [
                     {"q": "Which method shows the first 5 rows?", "options": ["df.top()", "df.head()", "df.preview()", "df.first()"], "correct": 1, "explanation": "head() returns the first rows."},
                     {"q": "What does df.info() show?", "options": ["Row data", "Column dtypes & non-null counts", "Charts", "SQL query"], "correct": 1, "explanation": "info() summarizes structure and missing values."},
                 ]}),
                ("Cleaning Missing & Messy Data",
                 "## Missing values\n\n`isna()`, `dropna()`, `fillna()`, `interpolate()`.\n\n## Types & duplicates\n\n`astype()`, `to_datetime()`, `duplicated()`, `drop_duplicates()`.\n\nRule of thumb: document every cleaning decision.",
                 None, None),
                ("Filtering, Grouping & Aggregation",
                 "## Boolean filtering\n\n```python\ndf[df[\"age\"] > 30]\n```\n\n## groupby\n\n```python\ndf.groupby(\"region\")[\"sales\"].agg([\"sum\", \"mean\", \"count\"])\n```",
                 None, None),
            ]),
            ("Analysis & Visualization", [
                ("Merging & Reshaping",
                 "## Joins\n\n`merge()`, `join()`, `concat()`.\n\n## Reshape\n\n`pivot_table()`, `melt()`, `stack()`/`unstack()` move between wide and long formats.",
                 None, None),
                ("Statistical Analysis with NumPy",
                 "## Descriptives\n\n`np.mean`, `np.median`, `np.std`, percentiles.\n\n## Hypothesis tests\n\n`t-test`, `chi-square` via `scipy.stats`. Always state null hypothesis first.",
                 None, None),
                ("Charts That Communicate",
                 "## Matplotlib / Seaborn\n\nBar for comparisons, line for trends, scatter for correlation, heatmap for matrices.\n\n```python\nimport seaborn as sns\nsns.scatterplot(data=df, x=\"ad_spend\", y=\"sales\")\n```",
                 None,
                 {"questions": [
                     {"q": "Which plot shows correlation between two variables?", "options": ["bar", "pie", "scatter", "histogram"], "correct": 2, "explanation": "Scatter plots reveal relationships between two numeric variables."},
                 ]}),
            ]),
            ("Capstone Project", [
                ("End-to-End: E-Commerce Sales Report",
                 "You will receive a raw 10k-row e-commerce export. Deliverables: cleaned dataset, 3 charts, a 1-page findings summary and reproducible notebook.\n\nRubric: correctness 40%, clarity 30%, reproducibility 30%.",
                 None, None),
            ]),
        ],
    },
    {
        "title": "UI/UX Design Essentials",
        "category": "Design",
        "price": None,
        "featured": 0,
        "certify": 0,
        "expiry": 0,
        "tags": "design, ui, ux, figma, usability",
        "intro": "Research, wireframe, prototype and test interfaces that users love.",
        "desc": "<p>Practical UI/UX course covering design thinking, user research, information architecture, wireframing in Figma, design systems and usability testing.</p>",
        "chapters": [
            ("Design Thinking & Research", [
                ("Empathy & Problem Framing",
                 "## Empathy map\n\nSays / Thinks / Does / Feels.\n\n## Problem statement\n\n\"[User] needs [need] because [insight]\" — keep it human, not feature-shaped.",
                 None,
                 {"questions": [
                     {"q": "What comes first in design thinking?", "options": ["Prototyping", "Empathize", "Test", "Ideate"], "correct": 1, "explanation": "Empathize with users before defining solutions."},
                 ]}),
                ("User Research Methods",
                 "## Qualitative\n\nInterviews, contextual inquiry, diary studies.\n\n## Quantitative\n\nSurveys, analytics, A/B tests.\n\nTriangulate both for confidence.",
                 None, None),
                ("Personas & Journey Maps",
                 "Synthesize research into 1-3 personas. Map their journey: awareness → consideration → decision → retention. Pain points become your opportunity backlog.",
                 None, None),
            ]),
            ("Design & Prototype", [
                ("Information Architecture & Wireframes",
                 "Card sorting, sitemaps, user flows.\n\nLow-fi wireframes first — test structure before pixels. Gray boxes are a feature, not a bug.",
                 None, None),
                ("Visual Design & Design Systems",
                 "Type scale, spacing rhythm (4/8pt grid), color contrast (WCAG AA = 4.5:1).\n\nComponent libraries keep products consistent as teams scale.",
                 None, None),
                ("Prototyping in Figma",
                 "Auto layout, components & variants, interactive prototyping, dev mode handoff.\n\nFigma is the industry standard — this lesson uses a real file walkthrough.",
                 "dQw4w9WgXcQ", None),
            ]),
            ("Validate & Iterate", [
                ("Usability Testing",
                 "Moderated vs unmoderated tests. Task-based scripts. Measure: task success, time-on-task, SUS score.\n\nFive users find ~85% of issues.",
                 None,
                 {"questions": [
                     {"q": "What does SUS measure?", "options": ["Loading speed", "System usability", "Server uptime", "SEO rank"], "correct": 1, "explanation": "SUS is a standardized usability questionnaire."},
                 ]}),
                ("Portfolio Case Study",
                 "Document one project end-to-end: brief → research → design → test → iterate. This is what hiring managers actually read.",
                 None, None),
            ]),
        ],
    },
    {
        "title": "Digital Marketing Strategy",
        "category": "Business",
        "price": 39,
        "featured": 0,
        "certify": 0,
        "expiry": 0,
        "tags": "marketing, seo, social-media, analytics, growth",
        "intro": "Build a full-funnel marketing plan — SEO, paid, email and analytics.",
        "desc": "<p>From positioning to measurement: segmentation, funnels, SEO/SEM, social, email automation and a metrics dashboard you can actually run.</p>",
        "chapters": [
            ("Strategy & Positioning", [
                ("Market Research & Segmentation",
                 "TAM/SAM/SOM sizing. Jobs-to-be-done interviews. Segment by behavior, not demographics alone.",
                 None, None),
                ("Positioning & Messaging",
                 "Category entry points, competitive alternatives, unique attributes, proof points.\n\nIf you can't say why you're different in one sentence, you're not positioned.",
                 None, None),
            ]),
            ("Acquisition Channels", [
                ("SEO Fundamentals",
                 "Keyword research, search intent, on-page basics, technical hygiene, link earning. SEO compounds — start early.",
                 None,
                 {"questions": [
                     {"q": "What is 'search intent'?", "options": ["Keyword volume", "Why a user searched", "Crawl budget", "Domain authority"], "correct": 1, "explanation": "Intent = the underlying goal behind a query."},
                 ]}),
                ("Paid Social & Search",
                 "Campaign structure, creative testing, CAC/LTV math, pixel setup and attribution windows.\n\nKill losers fast; scale winners with budget headroom.",
                 None, None),
                ("Email & Lifecycle Marketing",
                 "Welcome series, win-back flows, segmentation by lifecycle stage. Email still owns the highest ROI channel.",
                 None, None),
            ]),
            ("Measure & Optimize", [
                ("Analytics & Attribution",
                 "GA4 events, funnel analysis, UTM discipline, multi-touch attribution caveats.",
                 None, None),
                ("Growth Loops & Roadmap",
                 "Design loops where output becomes input (referrals, UGC). Prioritize with ICE scoring.",
                 None, None),
            ]),
        ],
    },
    {
        "title": "Public Speaking & Communication Skills",
        "category": "Personal Development",
        "price": None,
        "featured": 0,
        "certify": 0,
        "expiry": 0,
        "tags": "communication, public-speaking, soft-skills, confidence",
        "intro": "Structure talks, control nerves and communicate with clarity.",
        "desc": "<p>Practical communication course: story structure, slide design, voice & body language, handling Q&A and impromptu speaking drills.</p>",
        "chapters": [
            ("Foundations of Clear Communication", [
                ("The Pyramid Principle",
                 "Answer first, then support with grouped arguments. BLUF — bottom line up front. Audiences remember structure, not content.",
                 None,
                 {"questions": [
                     {"q": "What does BLUF stand for?", "options": ["Big List Under Format", "Bottom Line Up Front", "Brief Logic Unit Frame", "Basic Language Used First"], "correct": 1, "explanation": "Lead with the conclusion, then support it."},
                 ]}),
                ("Stories That Stick",
                 "Hero's journey compressed: context → tension → turn → resolution. One story beats ten facts.",
                 None, None),
                ("Voice, Pace & Pause",
                 "Record yourself. Vary pace for emphasis; pause before key points. Silence is a tool, not a failure.",
                 None, None),
            ]),
            ("Delivery & Practice", [
                ("Slides That Support, Not Substitute",
                 "6×6 rule, one idea per slide, images over bullet walls, high contrast.",
                 None, None),
                ("Body Language & Stage Presence",
                 "Ground your feet, open posture, purposeful gestures. Eye contact in 3-4-5 sweeps across the room.",
                 None, None),
                ("Handling Q&A & Difficult Moments",
                 "Bridge and pivot technique. Never bluff — 'I'll follow up on that' beats a wrong answer.",
                 None, None),
            ]),
            ("Capstone: Your 5-Minute Talk", [
                ("Record & Self-Review",
                 "Deliver a 5-minute talk on a topic you care about. Score yourself on structure, clarity, vocal variety and presence. Submit your recording notes for peer review.",
                 None, None),
            ]),
        ],
    },
]

# progress plan: student_email -> {course_title: percent}
PROGRESS = {
    "arjun.mehta@lms.demo": {
        "Python Programming Fundamentals": 100,
        "Data Analysis with Pandas & NumPy": 45,
        "UI/UX Design Essentials": 20,
        "Digital Marketing Strategy": 10,
        "Public Speaking & Communication Skills": 5,
    },
    "priya.shah@lms.demo": {
        "Python Programming Fundamentals": 70,
        "Data Analysis with Pandas & NumPy": 85,
        "UI/UX Design Essentials": 100,
        "Digital Marketing Strategy": 30,
        "Public Speaking & Communication Skills": 15,
    },
    "rohan.gupta@lms.demo": {
        "Python Programming Fundamentals": 40,
        "Data Analysis with Pandas & NumPy": 10,
        "UI/UX Design Essentials": 20,
        "Digital Marketing Strategy": 55,
        "Public Speaking & Communication Skills": 100,
    },
}

REVIEWS = {
    "Python Programming Fundamentals": [
        ("arjun.mehta@lms.demo", 5, "Exactly what I needed — the capstone project made Python click."),
        ("priya.shah@lms.demo", 4, "Clear explanations, quizzes are genuinely useful."),
        ("rohan.gupta@lms.demo", 5, "Best beginner Python course I've tried."),
    ],
    "Data Analysis with Pandas & NumPy": [
        ("priya.shah@lms.demo", 5, "The groupby chapter alone was worth it."),
        ("arjun.mehta@lms.demo", 4, "Hands-on datasets kept it interesting. More SQL would be nice."),
    ],
    "UI/UX Design Essentials": [
        ("priya.shah@lms.demo", 5, "Figma walkthrough was excellent."),
        ("rohan.gupta@lms.demo", 4, "Good structure; usability testing section could be deeper."),
    ],
    "Digital Marketing Strategy": [
        ("rohan.gupta@lms.demo", 4, "Practical frameworks, not fluff."),
        ("arjun.mehta@lms.demo", 3, "Solid basics; advanced paid channels need more depth."),
    ],
    "Public Speaking & Communication Skills": [
        ("rohan.gupta@lms.demo", 5, "Recorded my talk, got real feedback. Confidence boost."),
        ("priya.shah@lms.demo", 5, "Pyramid principle changed how I write emails too."),
    ],
}


def seed():
    log("== Users ==")
    teacher = upsert_user(TEACHER)
    students = [upsert_user(s) for s in STUDENTS]
    RESULTS["users"] = [teacher] + students

    log("== Categories ==")
    for c in ["Programming", "Data Science", "Design", "Business", "Personal Development"]:
        ensure_category(c)
    ensure_source("Website")

    images = prepare_images()

    log("== Courses ==")
    course_lessons = {}   # course_name -> ordered lesson names
    course_by_title = {}
    img_i = 0

    for spec in COURSES:
        title = spec["title"]
        if frappe.db.exists("LMS Course", {"title": title}):
            cname = frappe.db.get_value("LMS Course", {"title": title}, "name")
            log(f"  course exists: {title} ({cname})")
        else:
            course = frappe.new_doc("LMS Course")
            course.title = title
            course.description = spec["desc"]
            course.short_introduction = spec["intro"]
            course.image = images[img_i % len(images)]
            img_i += 1
            course.tags = spec["tags"]
            course.published = 1
            course.featured = spec.get("featured", 0)
            course.category = spec["category"]
            course.paid_course = 1 if spec["price"] else 0
            if spec["price"]:
                course.course_price = spec["price"]
                course.amount_usd = spec["price"]
                course.currency = "USD"
            course.enable_certification = spec.get("certify", 0)
            course.expiry = spec.get("expiry", 0) or None
            course.append("instructors", {"instructor": teacher})
            save(course)
            cname = course.name
            log(f"  created course: {title} -> {cname}")

            # chapters -> lessons -> quizzes (references attached afterwards
            # via repair_course_structure to avoid timestamp mismatches)
            for ch_title, lessons in spec["chapters"]:
                ch = frappe.new_doc("Course Chapter")
                ch.course = cname
                ch.title = ch_title
                save(ch)
                for l_title, body, yt, quiz_spec in lessons:
                    les = frappe.new_doc("Course Lesson")
                    les.chapter = ch.name
                    les.course = cname
                    les.title = l_title
                    les.body = body
                    if yt:
                        les.youtube = yt
                    save(les)
                    if quiz_spec:
                        make_quiz(f"{l_title} — Quiz", cname, les.name, quiz_spec)
                    course_lessons.setdefault(cname, []).append(les.name)

        course_by_title[title] = cname
        RESULTS["courses"].append(cname)

    # attach chapter/lesson references (fresh loads avoid TimestampMismatch)
    for cname in RESULTS["courses"]:
        repair_course_structure(cname)

    # rebuild lesson order for existing courses too
    for cname in RESULTS["courses"]:
        if cname not in course_lessons:
            rows = frappe.get_all(
                "Lesson Reference",
                filters={"parenttype": "Course Chapter"},
                fields=["parent", "lesson", "idx"],
            )
            ch_rows = frappe.get_all(
                "Chapter Reference",
                filters={"parent": cname, "parenttype": "LMS Course"},
                fields=["chapter", "idx"], order_by="idx",
            )
            ordered = []
            for cr in ch_rows:
                lrows = [r for r in rows if r.parent == cr.chapter]
                lrows.sort(key=lambda r: r.idx)
                ordered += [r.lesson for r in lrows]
            course_lessons[cname] = ordered

    log("== Payments ==")
    payments = {}  # (doc_name, member) -> payment name
    pay_i = 0
    for spec in COURSES:
        if not spec["price"]:
            continue
        cname = course_by_title[spec["title"]]
        for s in students:
            pay_i += 1
            existing = frappe.db.exists("LMS Payment", {
                "member": s, "payment_for_document_type": "LMS Course",
                "payment_for_document": cname})
            if existing:
                payments[(cname, s)] = existing
                continue
            p = frappe.new_doc("LMS Payment")
            p.billing_name = frappe.db.get_value("User", s, "full_name")
            p.member = s
            p.amount = spec["price"]
            p.amount_with_gst = spec["price"]
            p.currency = "USD"
            p.payment_received = 1
            p.payment_for_document_type = "LMS Course"
            p.payment_for_document = cname
            p.source = "Website"
            p.order_id = f"order_demo_{pay_i:03d}"
            p.payment_id = f"pay_demo_{pay_i:03d}"
            save(p)
            payments[(cname, s)] = p.name
            RESULTS["payments"].append(p.name)
            log(f"  payment: {spec['title']} <- {s} (${spec['price']})")

    log("== Enrollments + progress ==")
    enrollment_map = {}  # (student, course_title) -> enrollment name
    for s_email, s_plan in PROGRESS.items():
        s_name = frappe.db.get_value("User", s_email, "name")
        for c_title, pct in s_plan.items():
            cname = course_by_title[c_title]
            exist = frappe.db.exists("LMS Enrollment", {"member": s_name, "course": cname})
            if exist:
                enr = exist
                frappe.db.set_value("LMS Enrollment", enr, "progress", pct)
            else:
                e = frappe.new_doc("LMS Enrollment")
                e.member = s_name
                e.member_type = "Student"
                e.role = "Member"
                e.member_name = frappe.db.get_value("User", s_name, "full_name")
                e.course = cname
                e.progress = pct
                pay = payments.get((cname, s_name))
                if pay:
                    e.payment = pay
                save(e)
                enr = e.name
                RESULTS["enrollments"].append(e.name)
                log(f"  enrolled: {s_email} -> {c_title} ({pct}%)")
            enrollment_map[(s_name, cname)] = enr

            # per-lesson progress rows
            lessons = course_lessons.get(cname, [])
            if lessons:
                done = int(round(len(lessons) * pct / 100.0))
                # ensure chapter names for rows
                ch_of = {}
                for lr in frappe.get_all("Lesson Reference",
                                         filters={"lesson": ["in", lessons], "parenttype": "Course Chapter"},
                                         fields=["lesson", "parent"]):
                    ch_of[lr.lesson] = lr.parent
                for i, les in enumerate(lessons):
                    status = "Complete" if i < done else ("Partially Complete" if i == done and pct % 100 else "Incomplete")
                    if status == "Incomplete":
                        continue
                    dup = frappe.db.exists("LMS Course Progress", {
                        "member": s_name, "lesson": les})
                    if dup:
                        continue
                    cp = frappe.new_doc("LMS Course Progress")
                    cp.course = cname
                    cp.chapter = ch_of.get(les)
                    cp.lesson = les
                    cp.member = s_name
                    cp.member_name = frappe.db.get_value("User", s_name, "full_name")
                    cp.status = status
                    save(cp)
                    RESULTS["progress_rows"] += 1

    log("== Batch ==")
    batch_title = "Python Fundamentals — Cohort Batch"
    if frappe.db.exists("LMS Batch", {"title": batch_title}):
        batch_name = frappe.db.get_value("LMS Batch", {"title": batch_title}, "name")
        log(f"  batch exists: {batch_name}")
    else:
        py_course = course_by_title["Python Programming Fundamentals"]
        b = frappe.new_doc("LMS Batch")
        b.title = batch_title
        b.description = "Live mentor-led cohort for the Python Fundamentals course."
        b.batch_details = ("<p>12-week guided cohort covering the full Python course with "
                           "live classes, assignments and mentor support.</p>")
        b.start_date = today()
        b.end_date = str(add_days(today(), 84))
        b.start_time = "18:00:00"
        b.end_time = "20:00:00"
        b.timezone = "Asia/Kolkata"
        b.medium = "Online"
        b.seat_count = 30
        b.published = 1
        b.paid_batch = 1
        b.amount = 29
        b.amount_usd = 29
        b.currency = "USD"
        b.allow_self_enrollment = 1
        b.append("instructors", {"instructor": teacher})
        for s in students:
            b.append("students", {
                "student": s,
                "student_name": frappe.db.get_value("User", s, "full_name"),
                "username": s,
            })
        b.append("courses", {"course": py_course,
                             "title": frappe.db.get_value("LMS Course", py_course, "title")})
        save(b)
        batch_name = b.name
        RESULTS["batch"] = b.name
        log(f"  created batch: {b.name}")

        # batch subscription payments
        for s in students:
            exist = frappe.db.exists("LMS Payment", {
                "member": s, "payment_for_document_type": "LMS Batch",
                "payment_for_document": b.name})
            if exist:
                continue
            p = frappe.new_doc("LMS Payment")
            p.billing_name = frappe.db.get_value("User", s, "full_name")
            p.member = s
            p.amount = 29
            p.amount_with_gst = 29
            p.currency = "USD"
            p.payment_received = 1
            p.payment_for_document_type = "LMS Batch"
            p.payment_for_document = b.name
            p.source = "Website"
            p.order_id = f"order_batch_{s.split('@')[0]}"
            p.payment_id = f"pay_batch_{s.split('@')[0]}"
            save(p)
            RESULTS["payments"].append(p.name)
            log(f"  batch payment: {s} ($29)")

    log("== Certificates ==")
    cert_pairs = [
        ("arjun.mehta@lms.demo", "Python Programming Fundamentals"),
        ("priya.shah@lms.demo", "UI/UX Design Essentials"),
        ("rohan.gupta@lms.demo", "Public Speaking & Communication Skills"),
    ]
    for s_email, c_title in cert_pairs:
        s_name = frappe.db.get_value("User", s_email, "name")
        cname = course_by_title[c_title]
        if frappe.db.exists("LMS Certificate", {"member": s_name, "course": cname}):
            continue
        cert = frappe.new_doc("LMS Certificate")
        cert.issue_date = today()
        cert.course = cname
        cert.member = s_name
        cert.member_name = frappe.db.get_value("User", s_name, "full_name")
        cert.template = "Certificate"
        cert.course_title = frappe.db.get_value("LMS Course", cname, "title")
        cert.evaluator = teacher
        cert.evaluator_name = frappe.db.get_value("User", teacher, "full_name")
        cert.published = 1
        save(cert)
        RESULTS["certificates"].append(cert.name)
        log(f"  certificate: {s_email} <- {c_title}")

    log("== Reviews ==")
    # remove stray admin-owned reviews from earlier partial runs
    for r in frappe.get_all("LMS Course Review", filters={"owner": "Administrator"}, pluck="name"):
        frappe.delete_doc("LMS Course Review", r, ignore_permissions=True, force=True)
    for c_title, revs in REVIEWS.items():
        cname = course_by_title[c_title]
        for reviewer, rating, text in revs:
            if frappe.db.exists("LMS Course Review",
                                {"course": cname, "owner": reviewer}):
                continue
            frappe.set_user(reviewer)
            r = frappe.new_doc("LMS Course Review")
            r.course = cname
            r.rating = rating / 5.0
            r.review = text
            save(r)
            RESULTS["reviews"].append(r.name)
    frappe.set_user("Administrator")
    log(f"  {len(REVIEWS) and sum(len(v) for v in REVIEWS.values())} reviews created")

    frappe.db.commit()
    log("\n== DONE ==")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v)
                      for k, v in RESULTS.items()}, indent=2, default=str))


try:
    seed()
except Exception:
    frappe.db.rollback()
    import traceback
    traceback.print_exc()
    raise
finally:
    frappe.destroy()
